"""Unit tests for reporting service"""
import pytest
import tempfile
import os
from datetime import date, time, timedelta, datetime

from src.models.attendance import Attendance
from src.models.student import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.services.reporting_service import ReportingService


@pytest.fixture
def temp_db():
    """Create a temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database schema
    from src.utils.init_db import create_database
    create_database(path)
    
    yield path
    
    # Cleanup
    if os.path.exists(path):
        os.unlink(path)


def test_get_daily_attendance_empty(temp_db):
    """Test getting daily attendance when no records exist"""
    repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=repo)
    
    result = service.get_daily_attendance(date.today())
    
    assert result == []


def test_get_daily_attendance_with_records(temp_db):
    """Test getting daily attendance with existing records"""
    repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=repo)
    
    # Add some attendance records
    today = date.today()
    attendance1 = Attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A",
        date=today,
        time=time(8, 0),
        status="Present"
    )
    attendance2 = Attendance(
        nis="67890",
        student_name="Jane Smith",
        class_name="10A",
        date=today,
        time=time(8, 5),
        status="Present"
    )
    
    repo.create(attendance1)
    repo.create(attendance2)
    
    result = service.get_daily_attendance(today)
    
    assert len(result) == 2
    assert result[0]['nis'] == "12345"
    assert result[1]['nis'] == "67890"


def test_search_attendance_no_filters(temp_db):
    """Test searching attendance with no filters returns all records"""
    repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=repo)
    
    # Add attendance records
    for i in range(3):
        attendance = Attendance(
            nis=f"1234{i}",
            student_name=f"Student {i}",
            class_name="10A",
            date=date.today() - timedelta(days=i),
            time=time(8, 0),
            status="Present"
        )
        repo.create(attendance)
    
    # Search with wide date range
    filters = {
        'start_date': date.today() - timedelta(days=10),
        'end_date': date.today()
    }
    result = service.search_attendance(filters)
    
    assert len(result) == 3


def test_search_attendance_with_class_filter(temp_db):
    """Test searching attendance with class filter"""
    repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=repo)
    
    # Add attendance records for different classes
    attendance1 = Attendance(
        nis="12345",
        student_name="John Doe",
        class_name="10A",
        date=date.today(),
        time=time(8, 0),
        status="Present"
    )
    attendance2 = Attendance(
        nis="67890",
        student_name="Jane Smith",
        class_name="10B",
        date=date.today(),
        time=time(8, 5),
        status="Present"
    )
    
    repo.create(attendance1)
    repo.create(attendance2)
    
    # Search for class 10A only
    filters = {
        'start_date': date.today() - timedelta(days=1),
        'end_date': date.today(),
        'class_name': '10A'
    }
    result = service.search_attendance(filters)
    
    assert len(result) == 1
    assert result[0].class_name == "10A"


def test_get_attendance_statistics_single_student(temp_db):
    """Test getting statistics for a single student"""
    repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=repo)
    
    # Add attendance records
    start_date = date.today() - timedelta(days=10)
    end_date = date.today()
    
    # Add 5 present records
    for i in range(5):
        attendance = Attendance(
            nis="12345",
            student_name="John Doe",
            class_name="10A",
            date=start_date + timedelta(days=i),
            time=time(8, 0),
            status="Present"
        )
        repo.create(attendance)
    
    stats = service.get_attendance_statistics(start_date, end_date, nis="12345")
    
    total_days = (end_date - start_date).days + 1
    assert stats['total_days'] == total_days
    assert stats['total_present'] == 5
    assert stats['total_absent'] == total_days - 5
    assert stats['attendance_percentage'] == round((5 / total_days) * 100, 2)


def test_generate_monthly_report_empty(temp_db):
    """Test generating monthly report with no students"""
    student_repo = StudentRepository(temp_db)
    attendance_repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
    
    today = date.today()
    report = service.generate_monthly_report(today.month, today.year)
    
    assert report == []


def test_generate_monthly_report_with_students(temp_db):
    """Test generating monthly report with students"""
    student_repo = StudentRepository(temp_db)
    attendance_repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
    
    # Add students
    student1 = Student(
        nis="12345",
        name="John Doe",
        class_name="10A",
        registered_date=datetime.now(),
        num_encodings=10
    )
    student2 = Student(
        nis="67890",
        name="Jane Smith",
        class_name="10A",
        registered_date=datetime.now(),
        num_encodings=10
    )
    
    student_repo.create(student1)
    student_repo.create(student2)
    
    today = date.today()
    report = service.generate_monthly_report(today.month, today.year)
    
    assert len(report) == 2
    assert report[0]['nis'] in ["12345", "67890"]
    assert report[1]['nis'] in ["12345", "67890"]


def test_get_class_aggregation(temp_db):
    """Test getting class aggregation statistics"""
    student_repo = StudentRepository(temp_db)
    attendance_repo = AttendanceRepository(temp_db)
    service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
    
    # Add students
    student1 = Student(
        nis="12345",
        name="John Doe",
        class_name="10A",
        registered_date=datetime.now(),
        num_encodings=10
    )
    student2 = Student(
        nis="67890",
        name="Jane Smith",
        class_name="10A",
        registered_date=datetime.now(),
        num_encodings=10
    )
    
    student_repo.create(student1)
    student_repo.create(student2)
    
    start_date = date.today() - timedelta(days=10)
    end_date = date.today()
    
    aggregation = service.get_class_aggregation(start_date, end_date, "10A")
    
    assert aggregation['class_name'] == "10A"
    assert aggregation['total_students'] == 2
    assert aggregation['total_days'] == (end_date - start_date).days + 1


def test_export_report_success(temp_db):
    """Test exporting report to CSV"""
    service = ReportingService()
    
    report_data = [
        {
            'nis': '12345',
            'name': 'John Doe',
            'class_name': '10A',
            'total_present': 20,
            'total_absent': 10,
            'attendance_percentage': 66.67
        },
        {
            'nis': '67890',
            'name': 'Jane Smith',
            'class_name': '10B',
            'total_present': 25,
            'total_absent': 5,
            'attendance_percentage': 83.33
        }
    ]
    
    # Create temporary file
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        success = service.export_report(report_data, filepath)
        
        assert success
        assert os.path.exists(filepath)
        
        # Verify file content
        import csv
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) == 2
            assert rows[0]['nis'] == '12345'
            assert rows[1]['nis'] == '67890'
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


def test_export_report_empty_data(temp_db):
    """Test exporting empty report returns False"""
    service = ReportingService()
    
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        success = service.export_report([], filepath)
        assert not success
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)
