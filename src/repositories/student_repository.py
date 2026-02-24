"""Student repository for database operations"""
import sqlite3
from typing import Optional, List
from datetime import datetime
from pathlib import Path

from src.models.student import Student
from src.utils.init_db import get_db_path


class StudentRepository:
    """Repository for student data access operations"""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize repository with database connection
        
        Args:
            db_path: Path to database file (uses config if None)
        """
        self.db_path = db_path or get_db_path()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection
        
        Returns:
            SQLite connection object
        """
        conn = sqlite3.connect(self.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        return conn
    
    def create(self, student: Student) -> bool:
        """Create a new student record
        
        Args:
            student: Student object to create
            
        Returns:
            True if successful, False otherwise
            
        Raises:
            ValueError: If student with same NIS already exists
            sqlite3.Error: If database operation fails
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO students (nis, name, class_name, registered_date, num_encodings)
                VALUES (?, ?, ?, ?, ?)
            """, (
                student.nis,
                student.name,
                student.class_name,
                student.registered_date,
                student.num_encodings
            ))
            
            conn.commit()
            return True
            
        except sqlite3.IntegrityError as e:
            if "UNIQUE constraint failed" in str(e):
                raise ValueError(f"Student with NIS {student.nis} already exists")
            raise
        
        finally:
            conn.close()
    
    def get_by_nis(self, nis: str) -> Optional[Student]:
        """Retrieve student by NIS
        
        Args:
            nis: Student identification number
            
        Returns:
            Student object if found, None otherwise
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT nis, name, class_name, registered_date, num_encodings
                FROM students
                WHERE nis = ?
            """, (nis,))
            
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return Student(
                nis=row['nis'],
                name=row['name'],
                class_name=row['class_name'],
                registered_date=datetime.fromisoformat(row['registered_date']) 
                    if isinstance(row['registered_date'], str)
                    else row['registered_date'],
                num_encodings=row['num_encodings']
            )
            
        finally:
            conn.close()
    
    def get_all(self) -> List[Student]:
        """Retrieve all students
        
        Returns:
            List of all Student objects
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT nis, name, class_name, registered_date, num_encodings
                FROM students
                ORDER BY name
            """)
            
            rows = cursor.fetchall()
            
            students = []
            for row in rows:
                students.append(Student(
                    nis=row['nis'],
                    name=row['name'],
                    class_name=row['class_name'],
                    registered_date=datetime.fromisoformat(row['registered_date'])
                        if isinstance(row['registered_date'], str)
                        else row['registered_date'],
                    num_encodings=row['num_encodings']
                ))
            
            return students
            
        finally:
            conn.close()
    
    def update(self, student: Student) -> bool:
        """Update existing student record
        
        Args:
            student: Student object with updated data
            
        Returns:
            True if successful, False if student not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                UPDATE students
                SET name = ?, class_name = ?, num_encodings = ?
                WHERE nis = ?
            """, (
                student.name,
                student.class_name,
                student.num_encodings,
                student.nis
            ))
            
            conn.commit()
            
            return cursor.rowcount > 0
            
        finally:
            conn.close()
    
    def delete(self, nis: str) -> bool:
        """Delete student record
        
        Args:
            nis: Student identification number
            
        Returns:
            True if successful, False if student not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                DELETE FROM students
                WHERE nis = ?
            """, (nis,))
            
            conn.commit()
            
            return cursor.rowcount > 0
            
        finally:
            conn.close()
    
    def exists(self, nis: str) -> bool:
        """Check if student exists
        
        Args:
            nis: Student identification number
            
        Returns:
            True if student exists, False otherwise
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM students
                WHERE nis = ?
            """, (nis,))
            
            row = cursor.fetchone()
            return row['count'] > 0
            
        finally:
            conn.close()
