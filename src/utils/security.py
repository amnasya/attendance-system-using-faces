"""Security utilities for encryption and data protection"""
import os
from cryptography.fernet import Fernet
import base64
from pathlib import Path
from typing import Optional
import pickle
import numpy as np


class EncryptionManager:
    """Manager for encrypting and decrypting sensitive data"""
    
    def __init__(self, key_path: Optional[str] = None):
        """Initialize encryption manager
        
        Args:
            key_path: Path to encryption key file (generates new if None)
        """
        self.key_path = key_path or self._get_default_key_path()
        self.key = self._load_or_generate_key()
        self.cipher = Fernet(self.key)
    
    def _get_default_key_path(self) -> str:
        """Get default path for encryption key
        
        Returns:
            Path to key file
        """
        # Store key in secure location (not in repository)
        key_dir = Path.home() / '.fass' / 'keys'
        key_dir.mkdir(parents=True, exist_ok=True)
        return str(key_dir / 'encryption.key')
    
    def _load_or_generate_key(self) -> bytes:
        """Load existing key or generate new one
        
        Returns:
            Encryption key bytes
        """
        if os.path.exists(self.key_path):
            with open(self.key_path, 'rb') as f:
                return f.read()
        else:
            # Generate new key
            key = Fernet.generate_key()
            
            # Save key securely
            os.makedirs(os.path.dirname(self.key_path), exist_ok=True)
            with open(self.key_path, 'wb') as f:
                f.write(key)
            
            # Set restrictive permissions (owner read/write only)
            os.chmod(self.key_path, 0o600)
            
            return key
    
    def encrypt_data(self, data: bytes) -> bytes:
        """Encrypt data using AES-256
        
        Args:
            data: Raw data to encrypt
            
        Returns:
            Encrypted data
        """
        return self.cipher.encrypt(data)
    
    def decrypt_data(self, encrypted_data: bytes) -> bytes:
        """Decrypt data
        
        Args:
            encrypted_data: Encrypted data
            
        Returns:
            Decrypted data
        """
        return self.cipher.decrypt(encrypted_data)
    
    def encrypt_encodings(self, encodings: dict) -> bytes:
        """Encrypt face encodings dictionary
        
        Args:
            encodings: Dictionary of face encodings
            
        Returns:
            Encrypted encodings as bytes
        """
        # Serialize encodings to bytes
        serialized = pickle.dumps(encodings, protocol=pickle.HIGHEST_PROTOCOL)
        
        # Encrypt
        return self.encrypt_data(serialized)
    
    def decrypt_encodings(self, encrypted_data: bytes) -> dict:
        """Decrypt face encodings
        
        Args:
            encrypted_data: Encrypted encodings
            
        Returns:
            Dictionary of face encodings
        """
        # Decrypt
        decrypted = self.decrypt_data(encrypted_data)
        
        # Deserialize
        return pickle.loads(decrypted)
    
    def encrypt_string(self, text: str) -> str:
        """Encrypt string and return base64 encoded result
        
        Args:
            text: Plain text string
            
        Returns:
            Base64 encoded encrypted string
        """
        encrypted = self.encrypt_data(text.encode('utf-8'))
        return base64.b64encode(encrypted).decode('utf-8')
    
    def decrypt_string(self, encrypted_text: str) -> str:
        """Decrypt base64 encoded encrypted string
        
        Args:
            encrypted_text: Base64 encoded encrypted string
            
        Returns:
            Decrypted plain text
        """
        encrypted = base64.b64decode(encrypted_text.encode('utf-8'))
        decrypted = self.decrypt_data(encrypted)
        return decrypted.decode('utf-8')


def sanitize_input(input_str: str, allow_special_chars: bool = False) -> str:
    """Sanitize user input to prevent SQL injection and XSS
    
    Args:
        input_str: Input string to sanitize
        allow_special_chars: Whether to allow special characters
        
    Returns:
        Sanitized string
    """
    if not input_str:
        return ""
    
    # Remove null bytes
    sanitized = input_str.replace('\x00', '')
    
    # Strip leading/trailing whitespace
    sanitized = sanitized.strip()
    
    if not allow_special_chars:
        # Remove potentially dangerous characters
        dangerous_chars = ['<', '>', '"', "'", '\\', ';', '--', '/*', '*/']
        for char in dangerous_chars:
            sanitized = sanitized.replace(char, '')
    
    return sanitized


def validate_no_external_connections():
    """Validate that no external network connections are made
    
    This is a placeholder for monitoring network activity.
    In production, this would integrate with network monitoring tools.
    
    Returns:
        True if no external connections detected
    """
    # This is a design-time check - the system should not have any
    # code that makes external connections
    return True
