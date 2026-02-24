"""Property-based tests for CSV format compliance

Feature: face-attendance-system, Property 12: CSV format compliance
Validates: Requirements 3.5
"""
import tempfile
import shutil
import csv
from pathlib import Path
from datetime import date, time
from hypothesis import given, strategies as st, settings, HealthCheck
import gc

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
def attendance_strategy(draw):
    """Generate valid attendance record"""
    return Attendance(
        nis=draw(valid_nis_strategy()),
        student_name=draw(valid_name_strategy()),
        class_name=draw(valid_class_strategy()),
        date=draw(st.dates(min_value=date(2024, 1, 1), max_value=date(2025, 12, 31))),
        time=draw(st.times()),
        status=draw(st.sampled_from(['Present', 'Absent', 'Late']))
    )


def create_test_environment():
    """Create temporary test environment"""
    temp_path = tempfile.mkdtemp()
    temp_dir = Path(temp_path)
    
    # Create test database
    db_path = temp_dir / "test.db"
    create_database(str(db_path))
    
    repository = AttendanceRepository(str(db_path))
    
    return repository, temp_dir


def cleanup_test_environment(temp_dir):
    """Cleanup test environment"""
    try:
        gc.collect()
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass


# Feature: face-attendance-system, Property 12: CSV format compliance
# Validates: Requirements 3.5
@settings(max_examples=100, suppress_health_check=[HealthCheck.function_scoped_fixture], deadline=None)
@given(attendance_record=attendance_strategy())
def test_csv_format_compliance(attendance_record):
    """
    Property: For any attendance record saved to CSV, the output file should be 
    valid CSV format with all required columns
    
    This test verifies that CSV export produces properly formatted CSV files
    with all required columns present and parseable.
    """
    repository, temp_dir = create_test_environment()
    
    try:
        # Create the attendance record in database
        attendance_id = repository.create(attendance_record)
        assert attendance_id is not None
        
        # Export to CSV
        csv_path = temp_dir / "test_export.csv"
        success = repository.export_to_csv([attendance_record], str(csv_path))
        
        assert success, "CSV export should succeed"
        assert csv_path.exists(), "CSV file should be created"
        
        # Verify CSV format compliance
        with open(csv_path, 'r', encoding='utf-8', newline='') as csvfile:
            # Check that file can be parsed as CSV
            reader = csv.DictReader(csvfile)
            
            # Verify required columns are present
            required_columns = {'id', 'nis', 'student_name', 'class_name', 'date', 'time', 'status'}
            assert reader.fieldnames is not None, "CSV should have field names"
            actual_columns = set(reader.fieldnames)
            assert required_columns.issubset(actual_columns), \
                f"CSV should contain all required columns. Missing: {required_columns - actual_columns}"
            
            # Read all rows to verify CSV is parseable
            rows = list(reader)
            assert len(rows) == 1, "CSV should contain exactly one record"
            
            # Verify data integrity
            row = rows[0]
            assert row['nis'] == attendance_record.nis, "NIS should match"
            assert row['student_name'] == attendance_record.student_name, "Student name should match"
            assert row['class_name'] == attendance_record.class_name, "Class name should match"
            assert row['date'] == attendance_record.date.isoformat(), "Date should match in ISO format"
            assert row['time'] == attendance_record.time.isoformat(), "Time should match in ISO format"
            assert row['status'] == attendance_record.status, "Status should match"
            
        # Verify CSV can be parsed by standard CSV module without errors
        with open(csv_path, 'r', encoding='utf-8', newline='') as csvfile:
            csv_reader = csv.reader(csvfile)
            lines = list(csv_reader)
            
            # Should have header + 1 data row
            assert len(lines) == 2, "CSV should have header and one data row"
            
            # Header should have correct number of columns
            assert len(lines[0]) == len(required_columns), "Header should have all required columns"
            
            # Data row should have same number of columns as header
            assert len(lines[1]) == len(lines[0]), "Data row should have same number of columns as header"
    
    finally:
        cleanup_test_environment(temp_dir)
