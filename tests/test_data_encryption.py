"""Property-based tests for data encryption

Feature: face-attendance-system, Property 21: Data encryption
Validates: Requirements 7.1
"""
import pytest
from hypothesis import given, strategies as st, settings
import numpy as np
import tempfile
import os
from pathlib import Path

from src.utils.security import EncryptionManager


# Custom strategies for test data
def generate_face_encoding():
    """Generate random face encoding (128-dimensional vector)"""
    return np.random.rand(128).astype(np.float64)


@st.composite
def encodings_dict_strategy(draw):
    """Generate random encodings dictionary"""
    num_students = draw(st.integers(min_value=1, max_value=10))
    encodings_dict = {}
    
    for i in range(num_students):
        nis = draw(st.text(min_size=5, max_size=10, 
                          alphabet=st.characters(whitelist_categories=('Nd',))))
        num_encodings = draw(st.integers(min_value=1, max_value=5))
        encodings = [generate_face_encoding() for _ in range(num_encodings)]
        encodings_dict[nis] = encodings
    
    return encodings_dict


class TestDataEncryption:
    """Test data encryption properties"""
    
    @given(text=st.text(min_size=1, max_size=1000))
    @settings(max_examples=100)
    def test_string_encryption_round_trip(self, text):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        For any string, encrypting then decrypting should return the original string
        """
        # Create encryption manager with temporary key
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Encrypt then decrypt
            encrypted = manager.encrypt_string(text)
            decrypted = manager.decrypt_string(encrypted)
            
            # Should get back original text
            assert decrypted == text
    
    @given(data=st.binary(min_size=1, max_size=10000))
    @settings(max_examples=100)
    def test_binary_encryption_round_trip(self, data):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        For any binary data, encrypting then decrypting should return the original data
        """
        # Create encryption manager with temporary key
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Encrypt then decrypt
            encrypted = manager.encrypt_data(data)
            decrypted = manager.decrypt_data(encrypted)
            
            # Should get back original data
            assert decrypted == data
    
    @given(encodings_dict=encodings_dict_strategy())
    @settings(max_examples=100)
    def test_encodings_encryption_round_trip(self, encodings_dict):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        For any face encodings dictionary, encrypting then decrypting should return
        equivalent encodings (within floating point precision)
        """
        # Create encryption manager with temporary key
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Encrypt then decrypt
            encrypted = manager.encrypt_encodings(encodings_dict)
            decrypted = manager.decrypt_encodings(encrypted)
            
            # Should have same keys
            assert set(decrypted.keys()) == set(encodings_dict.keys())
            
            # Should have same number of encodings per student
            for nis in encodings_dict.keys():
                assert len(decrypted[nis]) == len(encodings_dict[nis])
                
                # Each encoding should be equivalent (within floating point precision)
                for i in range(len(encodings_dict[nis])):
                    assert np.allclose(decrypted[nis][i], encodings_dict[nis][i])
    
    @given(text=st.text(min_size=1, max_size=1000))
    @settings(max_examples=100)
    def test_encrypted_data_is_different(self, text):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        For any string, the encrypted version should be different from the original
        """
        # Create encryption manager with temporary key
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Encrypt
            encrypted = manager.encrypt_string(text)
            
            # Encrypted should be different from original
            assert encrypted != text
    
    @given(text=st.text(min_size=1, max_size=1000))
    @settings(max_examples=100)
    def test_encryption_with_different_keys_produces_different_results(self, text):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        For any string, encrypting with different keys should produce different results
        """
        # Create two encryption managers with different keys
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path1 = os.path.join(tmpdir, 'test1.key')
            key_path2 = os.path.join(tmpdir, 'test2.key')
            
            manager1 = EncryptionManager(key_path=key_path1)
            manager2 = EncryptionManager(key_path=key_path2)
            
            # Encrypt with both keys
            encrypted1 = manager1.encrypt_string(text)
            encrypted2 = manager2.encrypt_string(text)
            
            # Results should be different
            assert encrypted1 != encrypted2
    
    def test_key_storage_is_secure(self):
        """
        Feature: face-attendance-system, Property 21: Data encryption
        Validates: Requirements 7.1
        
        Encryption keys should be stored with restrictive permissions
        """
        # Create encryption manager with temporary key
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Check that key file exists
            assert os.path.exists(key_path)
            
            # Check permissions (should be 0o600 - owner read/write only)
            # Note: This test may not work on Windows
            if os.name != 'nt':  # Skip on Windows
                stat_info = os.stat(key_path)
                permissions = stat_info.st_mode & 0o777
                assert permissions == 0o600, f"Expected 0o600, got {oct(permissions)}"
