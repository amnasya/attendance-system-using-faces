"""User data model for authentication"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional


@dataclass
class User:
    """User model for dashboard authentication and authorization"""
    username: str  # Primary key
    password_hash: str
    role: str  # "admin" or "teacher"
    created_date: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert user data to dictionary for JSON serialization
        
        Note: Password hash is excluded from serialization for security
        
        Returns:
            Dictionary containing user fields (excluding password_hash)
        """
        return {
            'username': self.username,
            'role': self.role,
            'created_date': self.created_date.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], password_hash: str = "") -> 'User':
        """Create User instance from dictionary
        
        Args:
            data: Dictionary containing user fields
            password_hash: Password hash (not included in dict for security)
            
        Returns:
            User instance
        """
        return cls(
            username=data['username'],
            password_hash=password_hash,
            role=data['role'],
            created_date=datetime.fromisoformat(data['created_date']) 
                if isinstance(data['created_date'], str) 
                else data['created_date']
        )
    
    def __post_init__(self):
        """Validate user data after initialization"""
        if not self.username or not self.username.strip():
            raise ValueError("Username cannot be empty")
        if not self.password_hash:
            raise ValueError("Password hash cannot be empty")
        if self.role not in ["admin", "teacher"]:
            raise ValueError("Role must be 'admin' or 'teacher'")
