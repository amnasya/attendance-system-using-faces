"""Property-based tests for error handling preserves data

Feature: face-attendance-system, Property 20: Error handling preserves data
Validates: Requirements 6.4
"""
import tempfile
import shutil
import sqlite3
from pathlib import Path
from datetime import date, time
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, settings, HealthCheck, assume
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
    
    repository = AttendanceRepository(str(db_path))
    service = AttendanceLoggingService(repository, config)
    
    return service, repository, temp_dir


def cleanup_test_environment(temp_dir):
    """Cleanup test environment"""
    try:
        gc.collect()
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass


# Feature: face-attendance-system, Property 20: Error handling preserves data
# Validates: Requirements 6.4
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture], deadline=None)
@given(attendance_data=attendance_data_strategy())
def test_error_handling_preserves_data_with_retry(attendance_data):
    """
    Property: For any error condition during attendance recording (database error, 
    file system error), no data should be lost and the system should recover gracefully
    
    This test verifies that the retry mechanism successfully saves data even when
    initial attempts fail.
    """
    service, repository, temp_dir = create_test_environment()
    
    try:
        # Create a mock that fails once then succeeds
        original_create = repository.create
        call_count = [0]
        
        def failing_create(attendance):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call fails with database error
                raise sqlite3.OperationalError("database is locked")
            else:
                # Subsequent calls succeed
                return original_create(attendance)
        
        # Patch the repository's create method
        with patch.object(repository, 'create', side_effect=failing_create):
            # Record attendance - should succeed despite first failure
            attendance_id = service.record_attendance(
                nis=attendance_data['nis'],
                student_name=attendance_data['student_name'],
                class_name=attendance_data['class_name'],
                status=attendance_data['status']
            )
        
        # Verify data was saved (retry succeeded)
        assert attendance_id is not None, "Attendance should be recorded after retry"
        
        # Verify data can be retrieved
        record = repository.get_by_id(attendance_id)
        assert record is not None, "Record should exist in database"
        assert record.nis == attendance_data['nis'], "NIS should match"
        assert record.student_name == attendance_data['student_name'], "Student name should match"
        assert record.class_name == attendance_data['class_name'], "Class name should match"
        assert record.status == attendance_data['status'], "Status should match"
        
        # Verify retry was attempted (call_count should be > 1)
        assert call_count[0] > 1, "Retry mechanism should have been triggered"
    
    finally:
        cleanup_test_environment(temp_dir)


@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture], deadline=None)
@given(attendance_data=attendance_data_strategy())
def test_error_handling_csv_failure_does_not_lose_database_data(attendance_data):
    """
    Property: For any error during CSV logging, the database record should still be saved
    
    This test verifies that CSV export failures don't prevent database persistence.
    """
    service, repository, temp_dir = create_test_environment()
    
    try:
        # Mock CSV append to fail
        original_append = service._append_to_daily_log
        
        def failing_append(attendance):
            # Simulate CSV write failure
            raise IOError("Permission denied")
        
        with patch.object(service, '_append_to_daily_log', side_effect=failing_append):
            # Record attendance - database save should succeed even if CSV fails
            attendance_id = service.record_attendance(
                nis=attendance_data['nis'],
                student_name=attendance_data['student_name'],
                class_name=attendance_data['class_name'],
                status=attendance_data['status']
            )
        
        # Verify data was saved to database despite CSV failure
        assert attendance_id is not None, "Attendance should be recorded in database"
        
        # Verify data integrity in database
        record = repository.get_by_id(attendance_id)
        assert record is not None, "Record should exist in database"
        assert record.nis == attendance_data['nis'], "NIS should match"
        assert record.student_name == attendance_data['student_name'], "Student name should match"
        assert record.class_name == attendance_data['class_name'], "Class name should match"
        assert record.status == attendance_data['status'], "Status should match"
    
    finally:
        cleanup_test_environment(temp_dir)


@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture], deadline=None)
@given(attendance_data=attendance_data_strategy())
def test_error_handling_max_retries_exhausted(attendance_data):
    """
    Property: When all retry attempts are exhausted, the system should fail gracefully
    without corrupting data
    
    This test verifies that after max retries, the system returns None but doesn't
    leave the database in an inconsistent state.
    """
    service, repository, temp_dir = create_test_environment()
    
    try:
        # Create a mock that always fails
        def always_failing_create(attendance):
            raise sqlite3.OperationalError("database is locked")
        
        # Patch the repository's create method to always fail
        with patch.object(repository, 'create', side_effect=always_failing_create):
            # Record attendance - should fail after retries
            attendance_id = service.record_attendance(
                nis=attendance_data['nis'],
                student_name=attendance_data['student_name'],
                class_name=attendance_data['class_name'],
                status=attendance_data['status']
            )
        
        # Verify that None is returned (graceful failure)
        assert attendance_id is None, "Should return None when all retries fail"
        
        # Verify database is still in consistent state (no partial records)
        all_records = repository.get_by_date(date.today())
        # Should have no records for this student since save failed
        matching_records = [r for r in all_records if r.nis == attendance_data['nis']]
        assert len(matching_records) == 0, "No partial records should exist after failure"
    
    finally:
        cleanup_test_environment(temp_dir)
