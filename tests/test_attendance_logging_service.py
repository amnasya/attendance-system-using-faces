"""Tests for attendance logging service"""
import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import date, datetime, time
import csv

from src.services.attendance_logging_service import AttendanceLoggingService
from src.repositories.attendance_repository import AttendanceRepository
from src.models.attendance import Attendance
from src.utils.init_db import create_database


@pytest.fixture
def temp_dir():
    """Create temporary directory for test files"""
    temp_path = tempfile.mkdtemp()
    yield Path(temp_path)
    shutil.rmtree(temp_path)


@pytest.fixture
def test_db(temp_dir):
    """Create test database"""
    db_path = temp_dir / "test.db"
    create_database(str(db_path))
    return str(db_path)


@pytest.fixture
def test_config(temp_dir):
    """Create test configuration"""
    return {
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


@pytest.fixture
def logging_service(test_db, test_config):
    """Create attendance logging service with test configuration"""
    repository = AttendanceRepository(test_db)
    return AttendanceLoggingService(repository, test_config)


def test_record_attendance_creates_record(logging_service, test_db):
    """Test that recording attendance creates a database record"""
    # Record attendance
    attendance_id = logging_service.record_attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A"
    )
    
    # Verify record was created
    assert attendance_id is not None
    
    # Verify record exists in database
    repository = AttendanceRepository(test_db)
    record = repository.get_by_id(attendance_id)
    
    assert record is not None
    assert record.nis == "12345"
    assert record.student_name == "John Doe"
    assert record.class_name == "10A"
    assert record.status == "Present"


def test_record_attendance_creates_daily_log(logging_service, test_config):
    """Test that recording attendance creates daily CSV log"""
    # Record attendance
    logging_service.record_attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A"
    )
    
    # Check that daily log file was created
    log_path = logging_service.get_daily_log_path()
    assert log_path.exists()
    
    # Verify CSV content
    with open(log_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)
        
        assert len(rows) == 1
        assert rows[0]['nis'] == "12345"
        assert rows[0]['student_name'] == "John Doe"
        assert rows[0]['class_name'] == "10A"


def test_record_attendance_prevents_duplicates(logging_service):
    """Test that duplicate attendance on same day is prevented"""
    # Record attendance first time
    attendance_id = logging_service.record_attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A"
    )
    assert attendance_id is not None
    
    # Try to record again on same day
    with pytest.raises(ValueError, match="Attendance already recorded"):
        logging_service.record_attendance(
            nis="12345",
            student_name="John Doe",
            class_name="10A"
        )


def test_create_daily_log_exports_all_records(logging_service, test_db):
    """Test that create_daily_log exports all attendance records for the day"""
    # Create multiple attendance records
    repository = AttendanceRepository(test_db)
    today = date.today()
    
    for i in range(3):
        attendance = Attendance(
            nis=f"1234{i}",
            student_name=f"Student {i}",
            class_name="10A",
            date=today,
            time=time(8, 0, i),
            status="Present"
        )
        repository.create(attendance)
    
    # Create daily log
    success = logging_service.create_daily_log(today)
    assert success
    
    # Verify log file contains all records
    log_path = logging_service.get_daily_log_path(today)
    with open(log_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)
        
        assert len(rows) == 3


def test_export_attendance_logs_date_range(logging_service, test_db, temp_dir):
    """Test exporting attendance logs for a date range"""
    # Create attendance records across multiple days
    repository = AttendanceRepository(test_db)
    
    for day in range(1, 4):
        attendance = Attendance(
            nis=f"12345",
            student_name="John Doe",
            class_name="10A",
            date=date(2024, 1, day),
            time=time(8, 0, 0),
            status="Present"
        )
        repository.create(attendance)
    
    # Export date range
    output_path = temp_dir / "export.csv"
    success = logging_service.export_attendance_logs(
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 3),
        output_filepath=str(output_path)
    )
    
    assert success
    assert output_path.exists()
    
    # Verify exported data
    with open(output_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)
        
        assert len(rows) == 3


def test_verify_daily_log_validates_file(logging_service):
    """Test that verify_daily_log correctly validates log files"""
    # Initially no log exists
    assert not logging_service.verify_daily_log()
    
    # Record attendance to create log
    logging_service.record_attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A"
    )
    
    # Now log should be valid
    assert logging_service.verify_daily_log()


def test_attendance_record_has_all_required_fields(logging_service, test_db):
    """Test that attendance records contain all required fields"""
    # Record attendance
    attendance_id = logging_service.record_attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A",
        status="Present"
    )
    
    # Retrieve record
    repository = AttendanceRepository(test_db)
    record = repository.get_by_id(attendance_id)
    
    # Verify all required fields are present
    assert record.nis is not None
    assert record.student_name is not None
    assert record.class_name is not None
    assert record.date is not None
    assert record.time is not None
    assert record.status is not None


def test_csv_export_preserves_data_integrity(logging_service, test_db, temp_dir):
    """Test that CSV export and import preserves data integrity"""
    # Create attendance record
    repository = AttendanceRepository(test_db)
    original = Attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A",
        date=date(2024, 1, 1),
        time=time(8, 30, 15),
        status="Present"
    )
    repository.create(original)
    
    # Export to CSV
    output_path = temp_dir / "export.csv"
    success = repository.export_to_csv([original], str(output_path))
    assert success
    
    # Read back from CSV
    with open(output_path, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)
        
        assert len(rows) == 1
        row = rows[0]
        
        # Verify all fields match
        assert row['nis'] == original.nis
        assert row['student_name'] == original.student_name
        assert row['class_name'] == original.class_name
        assert row['date'] == original.date.isoformat()
        assert row['time'] == original.time.isoformat()
        assert row['status'] == original.status



def test_csv_failure_does_not_prevent_database_save(logging_service, test_db, temp_dir):
    """Test that CSV write failures don't prevent database persistence"""
    from unittest.mock import patch
    
    # Mock CSV append to fail
    with patch.object(logging_service, '_append_to_daily_log', side_effect=IOError("Permission denied")):
        # Record attendance - should succeed despite CSV failure
        attendance_id = logging_service.record_attendance(
            nis="12345",
            student_name="John Doe",
            class_name="10A"
        )
    
    # Verify database record was created
    assert attendance_id is not None
    
    # Verify record exists in database
    repository = AttendanceRepository(test_db)
    record = repository.get_by_id(attendance_id)
    
    assert record is not None
    assert record.nis == "12345"
    assert record.student_name == "John Doe"
    assert record.class_name == "10A"


def test_database_retry_on_transient_error(logging_service, test_db):
    """Test that database save retries on transient errors"""
    import sqlite3
    from unittest.mock import patch
    
    repository = logging_service.repository
    original_create = repository.create
    call_count = [0]
    
    def failing_once_create(attendance):
        call_count[0] += 1
        if call_count[0] == 1:
            raise sqlite3.OperationalError("database is locked")
        return original_create(attendance)
    
    # Patch repository to fail once then succeed
    with patch.object(repository, 'create', side_effect=failing_once_create):
        attendance_id = logging_service.record_attendance(
            nis="12345",
            student_name="John Doe",
            class_name="10A"
        )
    
    # Verify record was created after retry
    assert attendance_id is not None
    assert call_count[0] > 1  # Verify retry occurred
    
    # Verify record exists
    record = repository.get_by_id(attendance_id)
    assert record is not None
