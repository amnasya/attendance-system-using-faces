"""Student data model"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional


@dataclass
class Student:
    """Student data model representing a registered student"""
    nis: str  # Student identification number (Primary key)
    name: str
    class_name: str
    registered_date: datetime = field(default_factory=datetime.now)
    num_encodings: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert student data to dictionary for JSON serialization
        
        Returns:
            Dictionary containing all student fields with serializable types
        """
        return {
            'nis': self.nis,
            'name': self.name,
            'class_name': self.class_name,
            'registered_date': self.registered_date.isoformat(),
            'num_encodings': self.num_encodings
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Student':
        """Create Student instance from dictionary
        
        Args:
            data: Dictionary containing student fields
            
        Returns:
            Student instance
        """
        return cls(
            nis=data['nis'],
            name=data['name'],
            class_name=data['class_name'],
            registered_date=datetime.fromisoformat(data['registered_date']) 
                if isinstance(data['registered_date'], str) 
                else data['registered_date'],
            num_encodings=data.get('num_encodings', 0)
        )
    
    def __post_init__(self):
        """Validate student data after initialization"""
        if not self.nis or not self.nis.strip():
            raise ValueError("NIS cannot be empty")
        if not self.name or not self.name.strip():
            raise ValueError("Name cannot be empty")
        if not self.class_name or not self.class_name.strip():
            raise ValueError("Class name cannot be empty")
        if self.num_encodings < 0:
            raise ValueError("Number of encodings cannot be negative")
