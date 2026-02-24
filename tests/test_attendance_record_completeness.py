"""Property-based tests for attendance record completeness

Feature: face-attendance-system, Property 8: Attendance record completeness
Validates: Requirements 3.1
"""
import tempfile
import shutil
from pathlib import Path
from datetime import date, time
from hypothesis import given, strategies as st, settings, HealthCheck
import gc

from src.services.attendance_logging_service import AttendanceLoggingService
from src.repositories.attendance_repository import AttendanceRepository
from src.models.attendance import Attendance
from src.utils.init_db import create_database


# Custom strategies for generating test data
@st.composite
def valid_nis_strategy(draw):
    """Generate valid NIS (student ID) strings"""
    return draw(st.text(
        alphabet=st.characters(whitelist_categories=('Nd', 'Lu', 'Ll')),
        min_size=5,
        max_size=15
    ).filter(lambda x: x.strip() != ''))


@st.composite
def valid_name_strategy(draw):
    """Generate valid student names"""
    return draw(st.text(
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Zs')),
        min_size=3,
        max_size=50
    ).filter(lambda x: x.strip() != ''))


@st.composite
def valid_class_strategy(draw):
    """Generate valid class names"""
    grade = draw(st.integers(min_value=10, max_value=12))
    section = draw(st.sampled_from(['A', 'B', 'C', 'D']))
    return f"{grade}{section}"


@st.composite
def attendance_data_strategy(draw):
    """Generate valid attendance data"""
    return {
        'nis': draw(valid_nis_strategy()),
        'student_name': draw(valid_name_strategy()),
        'class_name': draw(valid_class_strategy()),
        'status': draw(st.sampled_from(['Present', 'Absent', 'Late']))
    }


def create_test_environment():
    """Create temporary test environment"""
    temp_path = tempfile.mkdtemp()
    temp_dir = Path(temp_path)
    
    # Create test database
    db_path = temp_dir / "test.db"
    create_database(str(db_path))
    
    # Create test configuration
    config = {
        'logging': {
            'log_directory': str(temp_dir / 'logs'),
            'files': {
                'attendance': 'attendance.log'
            }
        },
        'attendance': {
            'csv_format': {
                'delimiter': ',',
                'encoding': 'utf-8'
            },
            'daily_log_prefix': 'attendance_'
        }
    }
    
    # Create logging service
    repository = AttendanceRepository(str(db_path))
    service = AttendanceLoggingService(repository, config)
    
    return service, repository, temp_dir


def cleanup_test_environment(temp_dir):
    """Cleanup test environment"""
    try:
        # Force garbage collection to release file handles
        gc.collect()
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass


# Feature: face-attendance-system, Property 8: Attendance record completeness
# Validates: Requirements 3.1
@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(attendance_data=attendance_data_strategy())
def test_attendance_record_completeness(attendance_data):
    """
    Property: For any successfully recognized student, the attendance record 
    should contain all required fields: student name, NIS, class, date, time, and status
    
    This test verifies that when attendance is recorded, all required fields
    are present and properly populated in the stored record.
    """
    service, repository, temp_dir = create_test_environment()
    
    try:
        # Record attendance
        attendance_id = service.record_attendance(
            nis=attendance_data['nis'],
            student_name=attendance_data['student_name'],
            class_name=attendance_data['class_name'],
            status=attendance_data['status']
        )
        
        # Verify record was created
        assert attendance_id is not None, "Attendance record should be created"
        
        # Retrieve the record
        record = repository.get_by_id(attendance_id)
        
        # Verify all required fields are present and not None
        assert record is not None, "Record should exist in database"
        assert record.nis is not None, "NIS field should be present"
        assert record.student_name is not None, "Student name field should be present"
        assert record.class_name is not None, "Class name field should be present"
        assert record.date is not None, "Date field should be present"
        assert record.time is not None, "Time field should be present"
        assert record.status is not None, "Status field should be present"
        
        # Verify fields match input data
        assert record.nis == attendance_data['nis'], "NIS should match input"
        assert record.student_name == attendance_data['student_name'], "Student name should match input"
        assert record.class_name == attendance_data['class_name'], "Class name should match input"
        assert record.status == attendance_data['status'], "Status should match input"
        
        # Verify date and time are set to current values
        assert isinstance(record.date, date), "Date should be a date object"
        assert isinstance(record.time, time), "Time should be a time object"
        assert record.date == date.today(), "Date should be today"
    
    finally:
        cleanup_test_environment(temp_dir)
