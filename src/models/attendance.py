"""Attendance data model"""
from dataclasses import dataclass, field
from datetime import datetime, date, time
from typing import Dict, Any, Optional


@dataclass
class Attendance:
    """Attendance record model representing a student's attendance entry"""
    nis: str  # Foreign key to Student
    student_name: str
    class_name: str
    date: date
    time: time
    status: str = "Present"
    id: Optional[int] = None  # Auto-increment primary key, None for new records
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert attendance record to dictionary for JSON serialization
        
        Returns:
            Dictionary containing all attendance fields with serializable types
        """
        return {
            'id': self.id,
            'nis': self.nis,
            'student_name': self.student_name,
            'class_name': self.class_name,
            'date': self.date.isoformat(),
            'time': self.time.isoformat(),
            'status': self.status
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Attendance':
        """Create Attendance instance from dictionary
        
        Args:
            data: Dictionary containing attendance fields
            
        Returns:
            Attendance instance
        """
        return cls(
            id=data.get('id'),
            nis=data['nis'],
            student_name=data['student_name'],
            class_name=data['class_name'],
            date=date.fromisoformat(data['date']) if isinstance(data['date'], str) else data['date'],
            time=time.fromisoformat(data['time']) if isinstance(data['time'], str) else data['time'],
            status=data.get('status', 'Present')
        )
    
    def __post_init__(self):
        """Validate attendance data after initialization"""
        if not self.nis or not self.nis.strip():
            raise ValueError("NIS cannot be empty")
        if not self.student_name or not self.student_name.strip():
            raise ValueError("Student name cannot be empty")
        if not self.class_name or not self.class_name.strip():
            raise ValueError("Class name cannot be empty")
        if not isinstance(self.date, date):
            raise ValueError("Date must be a date object")
        if not isinstance(self.time, time):
            raise ValueError("Time must be a time object")
        if self.status not in ["Present", "Absent", "Late"]:
            raise ValueError("Status must be 'Present', 'Absent', or 'Late'")
