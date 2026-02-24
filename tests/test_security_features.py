"""Unit tests for security features

Tests encryption, input sanitization, and other security utilities
"""
import pytest
import tempfile
import os
from pathlib import Path

from src.utils.security import EncryptionManager, sanitize_input, validate_no_external_connections


class TestEncryptionDecryption:
    """Test encryption and decryption functionality"""
    
    def test_encrypt_decrypt_string(self):
        """Test encrypting and decrypting a string"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            original = "sensitive data"
            encrypted = manager.encrypt_string(original)
            decrypted = manager.decrypt_string(encrypted)
            
            assert decrypted == original
            assert encrypted != original
    
    def test_encrypt_decrypt_binary_data(self):
        """Test encrypting and decrypting binary data"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            original = b"binary data \x00\x01\x02"
            encrypted = manager.encrypt_data(original)
            decrypted = manager.decrypt_data(encrypted)
            
            assert decrypted == original
            assert encrypted != original
    
    def test_encryption_produces_different_output(self):
        """Test that encryption produces different output each time"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            original = "test data"
            encrypted1 = manager.encrypt_string(original)
            encrypted2 = manager.encrypt_string(original)
            
            # Due to random IV, encrypted values should be different
            assert encrypted1 != encrypted2
            
            # But both should decrypt to same value
            assert manager.decrypt_string(encrypted1) == original
            assert manager.decrypt_string(encrypted2) == original
    
    def test_different_keys_produce_different_encryption(self):
        """Test that different keys produce different encrypted output"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path1 = os.path.join(tmpdir, 'test1.key')
            key_path2 = os.path.join(tmpdir, 'test2.key')
            
            manager1 = EncryptionManager(key_path=key_path1)
            manager2 = EncryptionManager(key_path=key_path2)
            
            original = "test data"
            encrypted1 = manager1.encrypt_string(original)
            encrypted2 = manager2.encrypt_string(original)
            
            # Different keys should produce different output
            assert encrypted1 != encrypted2
            
            # Each manager can only decrypt its own encryption
            assert manager1.decrypt_string(encrypted1) == original
            assert manager2.decrypt_string(encrypted2) == original
            
            # Cross-decryption should fail
            with pytest.raises(Exception):
                manager1.decrypt_string(encrypted2)
    
    def test_key_persistence(self):
        """Test that encryption key persists across manager instances"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            
            # Create first manager and encrypt
            manager1 = EncryptionManager(key_path=key_path)
            original = "test data"
            encrypted = manager1.encrypt_string(original)
            
            # Create second manager with same key path
            manager2 = EncryptionManager(key_path=key_path)
            decrypted = manager2.decrypt_string(encrypted)
            
            # Should decrypt successfully
            assert decrypted == original
    
    def test_key_file_permissions(self):
        """Test that key file has restrictive permissions"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Check that key file exists
            assert os.path.exists(key_path)
            
            # Check permissions (Unix only)
            if os.name != 'nt':  # Skip on Windows
                stat_info = os.stat(key_path)
                permissions = stat_info.st_mode & 0o777
                assert permissions == 0o600, f"Expected 0o600, got {oct(permissions)}"
    
    def test_encrypt_empty_string(self):
        """Test encrypting empty string"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            original = ""
            encrypted = manager.encrypt_string(original)
            decrypted = manager.decrypt_string(encrypted)
            
            assert decrypted == original
    
    def test_encrypt_large_data(self):
        """Test encrypting large data"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Create large string (1MB)
            original = "x" * (1024 * 1024)
            encrypted = manager.encrypt_string(original)
            decrypted = manager.decrypt_string(encrypted)
            
            assert decrypted == original


class TestInputSanitization:
    """Test input sanitization functionality"""
    
    def test_sanitize_normal_input(self):
        """Test sanitizing normal input"""
        result = sanitize_input("John Doe")
        assert result == "John Doe"
    
    def test_sanitize_removes_sql_injection_attempts(self):
        """Test that SQL injection attempts are sanitized"""
        # Test various SQL injection patterns
        inputs = [
            "'; DROP TABLE students; --",
            "1' OR '1'='1",
            "admin'--",
            "' OR 1=1--",
        ]
        
        for inp in inputs:
            result = sanitize_input(inp)
            # Should remove dangerous characters
            assert "'" not in result
            assert "--" not in result
            assert ";" not in result
    
    def test_sanitize_removes_xss_attempts(self):
        """Test that XSS attempts are sanitized"""
        inputs = [
            "<script>alert('xss')</script>",
            "<img src=x onerror=alert('xss')>",
            "<iframe src='malicious.com'>",
        ]
        
        for inp in inputs:
            result = sanitize_input(inp)
            # Should remove dangerous characters
            assert "<" not in result
            assert ">" not in result
    
    def test_sanitize_removes_null_bytes(self):
        """Test that null bytes are removed"""
        result = sanitize_input("test\x00data")
        assert "\x00" not in result
        assert result == "testdata"
    
    def test_sanitize_strips_whitespace(self):
        """Test that leading/trailing whitespace is stripped"""
        result = sanitize_input("  test data  ")
        assert result == "test data"
    
    def test_sanitize_empty_string(self):
        """Test sanitizing empty string"""
        result = sanitize_input("")
        assert result == ""
    
    def test_sanitize_none_input(self):
        """Test sanitizing None input"""
        result = sanitize_input(None)
        assert result == ""
    
    def test_sanitize_with_special_chars_allowed(self):
        """Test sanitizing with special characters allowed"""
        result = sanitize_input("test@email.com", allow_special_chars=True)
        assert result == "test@email.com"
    
    def test_sanitize_removes_comment_markers(self):
        """Test that SQL comment markers are removed"""
        inputs = [
            "test /* comment */ data",
            "test */ data",
            "test /* data",
        ]
        
        for inp in inputs:
            result = sanitize_input(inp)
            assert "/*" not in result
            assert "*/" not in result
    
    def test_sanitize_removes_backslashes(self):
        """Test that backslashes are removed"""
        result = sanitize_input("test\\data")
        assert "\\" not in result
    
    def test_sanitize_preserves_alphanumeric(self):
        """Test that alphanumeric characters are preserved"""
        result = sanitize_input("Test123Data456")
        assert result == "Test123Data456"
    
    def test_sanitize_preserves_spaces(self):
        """Test that spaces are preserved"""
        result = sanitize_input("Test Data With Spaces")
        assert result == "Test Data With Spaces"
    
    def test_sanitize_multiple_dangerous_patterns(self):
        """Test sanitizing input with multiple dangerous patterns"""
        result = sanitize_input("<script>'; DROP TABLE users; --</script>")
        # Should remove all dangerous characters
        assert "<" not in result
        assert ">" not in result
        assert "'" not in result
        assert ";" not in result
        assert "--" not in result


class TestSecurityValidation:
    """Test security validation functions"""
    
    def test_validate_no_external_connections(self):
        """Test validation that no external connections are made"""
        # This is a design-time check
        result = validate_no_external_connections()
        assert result is True
    
    def test_encryption_manager_default_key_location(self):
        """Test that default key location is secure"""
        manager = EncryptionManager()
        
        # Key should be stored in user's home directory, not in project
        assert '.fass' in manager.key_path
        assert 'keys' in manager.key_path
        
        # Cleanup
        if os.path.exists(manager.key_path):
            os.remove(manager.key_path)
            # Try to remove parent directories if empty
            try:
                os.rmdir(os.path.dirname(manager.key_path))
                os.rmdir(os.path.dirname(os.path.dirname(manager.key_path)))
            except:
                pass


class TestSecurityIntegration:
    """Test integration of security features"""
    
    def test_encrypt_sanitized_input(self):
        """Test encrypting sanitized input"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Sanitize then encrypt
            original = "<script>alert('xss')</script>"
            sanitized = sanitize_input(original)
            encrypted = manager.encrypt_string(sanitized)
            decrypted = manager.decrypt_string(encrypted)
            
            # Should get back sanitized version
            assert decrypted == sanitized
            assert "<" not in decrypted
            assert ">" not in decrypted
    
    def test_multiple_encryption_operations(self):
        """Test multiple encryption operations with same manager"""
        with tempfile.TemporaryDirectory() as tmpdir:
            key_path = os.path.join(tmpdir, 'test.key')
            manager = EncryptionManager(key_path=key_path)
            
            # Encrypt multiple values
            values = ["value1", "value2", "value3"]
            encrypted_values = [manager.encrypt_string(v) for v in values]
            
            # All should be different
            assert len(set(encrypted_values)) == len(encrypted_values)
            
            # All should decrypt correctly
            decrypted_values = [manager.decrypt_string(e) for e in encrypted_values]
            assert decrypted_values == values


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
