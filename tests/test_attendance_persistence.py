"""Property-based tests for attendance data persistence

Feature: face-attendance-system, Property 9: Attendance persistence round-trip
Validates: Requirements 3.2
"""
import os
import tempfile
from datetime import datetime, date, time
from contextlib import contextmanager

import pytest
from hypothesis import given, strategies as st, settings

from src.models.attendance import Attendance
from src.models.student import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.utils.init_db import create_database


# Custom Hypothesis strategies for generating valid attendance data

@st.composite
def valid_nis_strategy(draw):
    """Generate valid NIS (student ID) - non-empty numeric string"""
    length = draw(st.integers(min_value=5, max_value=10))
    digits = draw(st.lists(st.sampled_from('0123456789'), min_size=length, max_size=length))
    return ''.join(digits)


@st.composite
def valid_name_strategy(draw):
    """Generate valid student name - non-empty alphabetic string with spaces"""
    num_parts = draw(st.integers(min_value=1, max_value=3))
    parts = []
    for _ in range(num_parts):
        part = draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
            min_size=2,
            max_size=15
        ))
        if part.strip():
            parts.append(part.strip())
    
    if not parts:
        parts = ['Student']
    
    return ' '.join(parts)


@st.composite
def valid_class_name_strategy(draw):
    """Generate valid class name"""
    grade = draw(st.integers(min_value=10, max_value=12))
    section = draw(st.sampled_from(['A', 'B', 'C', 'D', 'E']))
    return f"{grade}{section}"


@st.composite
def attendance_strategy(draw):
    """Generate random valid attendance data
    
    This strategy generates attendance records with valid data that should pass
    all validation rules in the Attendance model.
    """
    nis = draw(valid_nis_strategy())
    student_name = draw(valid_name_strategy())
    class_name = draw(valid_class_name_strategy())
    
    # Generate date within reasonable range (last year to next month)
    attendance_date = draw(st.dates(
        min_value=date(2023, 1, 1),
        max_value=date(2025, 12, 31)
    ))
    
    # Generate time during school hours (7 AM to 5 PM)
    attendance_time = draw(st.times(
        min_value=time(7, 0, 0),
        max_value=time(17, 0, 0)
    ))
    
    # Generate valid status
    status = draw(st.sampled_from(['Present', 'Absent', 'Late']))
    
    return Attendance(
        nis=nis,
        student_name=student_name,
        class_name=class_name,
        date=attendance_date,
        time=attendance_time,
        status=status
    )


@contextmanager
def temp_database():
    """Context manager for creating a temporary database for testing"""
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    try:
        # Initialize database schema directly without using create_database
        # to avoid config.yaml dependency
        import sqlite3
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # Create students table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    nis TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    num_encodings INTEGER DEFAULT 0
                )
            """)
            
            # Create attendance table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nis TEXT NOT NULL,
                    student_name TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    date DATE NOT NULL,
                    time TIME NOT NULL,
                    status TEXT DEFAULT 'Present',
                    FOREIGN KEY (nis) REFERENCES students(nis),
                    UNIQUE(nis, date)
                )
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_attendance_nis_date 
                ON attendance(nis, date)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_attendance_date 
                ON attendance(date)
            """)
            
            conn.commit()
        finally:
            conn.close()
        
        yield db_path
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


class TestAttendancePersistenceRoundTrip:
    """Test suite for Property 9: Attendance persistence round-trip
    
    Property: For any attendance record created, saving it then retrieving it 
    from storage should return an equivalent record.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(attendance=attendance_strategy())
    def test_attendance_persistence_round_trip(self, attendance):
        """
        Feature: face-attendance-system, Property 9: Attendance persistence round-trip
        Validates: Requirements 3.2
        
        Test that storing an attendance record and then retrieving it returns equivalent data.
        
        For any valid attendance data:
        1. Create and store the attendance record in the database
        2. Retrieve the attendance record by ID
        3. Verify all fields match the original attendance record
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Act - Store the attendance record
            attendance_id = repository.create(attendance)
            
            # Assert - Creation should succeed and return an ID
            assert attendance_id is not None, "Failed to create attendance record"
            assert attendance_id > 0, "Invalid attendance ID returned"
            
            # Act - Retrieve the attendance record
            retrieved_attendance = repository.get_by_id(attendance_id)
            
            # Assert - Attendance should be found
            assert retrieved_attendance is not None, \
                f"Attendance with ID {attendance_id} not found after creation"
            
            # Assert - All fields should match (round-trip property)
            assert retrieved_attendance.id == attendance_id, "ID mismatch after round-trip"
            assert retrieved_attendance.nis == attendance.nis, "NIS mismatch after round-trip"
            assert retrieved_attendance.student_name == attendance.student_name, \
                "Student name mismatch after round-trip"
            assert retrieved_attendance.class_name == attendance.class_name, \
                "Class name mismatch after round-trip"
            assert retrieved_attendance.date == attendance.date, "Date mismatch after round-trip"
            assert retrieved_attendance.time == attendance.time, "Time mismatch after round-trip"
            assert retrieved_attendance.status == attendance.status, "Status mismatch after round-trip"

    
    @settings(max_examples=100, deadline=None)
    @given(attendance=attendance_strategy())
    def test_attendance_exists_after_creation(self, attendance):
        """
        Additional property: Attendance should exist after creation
        
        For any valid attendance data:
        1. Create and store the attendance record
        2. Check if attendance exists for that student and date
        3. Verify exists() returns True
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Act
            repository.create(attendance)
            exists = repository.exists(attendance.nis, attendance.date)
            
            # Assert
            assert exists, \
                f"Attendance for student {attendance.nis} on {attendance.date} should exist after creation"
    
    @settings(max_examples=50, deadline=None)
    @given(attendance=attendance_strategy())
    def test_duplicate_attendance_raises_error(self, attendance):
        """
        Additional property: Creating duplicate attendance (same NIS and date) should raise error
        
        For any valid attendance data:
        1. Create and store the attendance record
        2. Attempt to create another attendance for same student and date
        3. Verify ValueError is raised
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Act - Create first attendance record
            repository.create(attendance)
            
            # Act & Assert - Attempt to create duplicate should raise ValueError
            with pytest.raises(ValueError, match="already recorded"):
                repository.create(attendance)
    
    @settings(max_examples=100, deadline=None)
    @given(attendance=attendance_strategy())
    def test_attendance_retrievable_by_date(self, attendance):
        """
        Additional property: Attendance should be retrievable by date
        
        For any valid attendance data:
        1. Create and store the attendance record
        2. Retrieve all attendance records for that date
        3. Verify the created record is in the results
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Act
            attendance_id = repository.create(attendance)
            records_by_date = repository.get_by_date(attendance.date)
            
            # Assert - Should find at least one record
            assert len(records_by_date) > 0, \
                f"No attendance records found for date {attendance.date}"
            
            # Assert - Our record should be in the results
            found = any(record.id == attendance_id for record in records_by_date)
            assert found, \
                f"Created attendance record (ID {attendance_id}) not found in date query results"
    
    @settings(max_examples=100, deadline=None)
    @given(attendance=attendance_strategy())
    def test_attendance_retrievable_by_student(self, attendance):
        """
        Additional property: Attendance should be retrievable by student NIS
        
        For any valid attendance data:
        1. Create and store the attendance record
        2. Retrieve all attendance records for that student
        3. Verify the created record is in the results
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Act
            attendance_id = repository.create(attendance)
            records_by_student = repository.get_by_student(attendance.nis)
            
            # Assert - Should find at least one record
            assert len(records_by_student) > 0, \
                f"No attendance records found for student {attendance.nis}"
            
            # Assert - Our record should be in the results
            found = any(record.id == attendance_id for record in records_by_student)
            assert found, \
                f"Created attendance record (ID {attendance_id}) not found in student query results"
