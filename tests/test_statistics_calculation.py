"""Property-based tests for statistics calculation correctness

Feature: face-attendance-system, Property 15: Statistics calculation correctness
Validates: Requirements 4.3
"""
import pytest
import tempfile
import os
from datetime import date, time, timedelta
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path

from src.models.attendance import Attendance
from src.models.student import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.services.reporting_service import ReportingService


# Custom strategies for generating test data
@st.composite
def attendance_record_strategy(draw):
    """Generate random valid attendance record"""
    nis = draw(st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    student_name = draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'Zs'))))
    class_name = draw(st.sampled_from(['10A', '10B', '11A', '11B', '12A', '12B']))
    
    # Generate date within a reasonable range
    days_offset = draw(st.integers(min_value=0, max_value=30))
    record_date = date.today() - timedelta(days=days_offset)
    
    # Generate time
    hour = draw(st.integers(min_value=7, max_value=16))
    minute = draw(st.integers(min_value=0, max_value=59))
    record_time = time(hour, minute)
    
    status = draw(st.sampled_from(['Present', 'Absent', 'Late']))
    
    return Attendance(
        nis=nis,
        student_name=student_name,
        class_name=class_name,
        date=record_date,
        time=record_time,
        status=status
    )


def create_temp_db():
    """Create a temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database schema
    from src.utils.init_db import create_database
    create_database(path)
    
    return path


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=30))
def test_statistics_total_days_calculation(records):
    """
    Feature: face-attendance-system, Property 15: Statistics calculation correctness
    Validates: Requirements 4.3
    
    For any date range, the total_days calculation should equal
    (end_date - start_date).days + 1
    """
    # Setup
    temp_db = create_temp_db()
    try:
        repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=repo)
        
        # Insert all records
        for record in records:
            try:
                repo.create(record)
            except ValueError:
                pass
        
        # Define a date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get statistics
        stats = service.get_attendance_statistics(start_date, end_date)
        
        # Calculate expected total days
        expected_total_days = (end_date - start_date).days + 1
        
        # Verify
        assert stats['total_days'] == expected_total_days, \
            f"Total days {stats['total_days']} doesn't match expected {expected_total_days}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=30))
def test_statistics_present_count(records):
    """
    Feature: face-attendance-system, Property 15: Statistics calculation correctness
    Validates: Requirements 4.3
    
    For any set of attendance records, the total_present count should equal
    the number of records with status "Present"
    """
    # Setup
    temp_db = create_temp_db()
    try:
        repo = AttendanceRepository(temp_db)
        student_repo = StudentRepository(temp_db)
        service = ReportingService(attendance_repo=repo, student_repo=student_repo)
        
        # Insert all records
        inserted_records = []
        for record in records:
            try:
                repo.create(record)
                inserted_records.append(record)
            except ValueError:
                pass
        
        assume(len(inserted_records) > 0)
        
        # Pick a student that has records
        test_nis = inserted_records[0].nis
        
        # Define a date range that covers all records
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get statistics for that student
        stats = service.get_attendance_statistics(start_date, end_date, nis=test_nis)
        
        # Count expected present records
        expected_present = sum(1 for r in inserted_records 
                              if r.nis == test_nis and r.status == "Present")
        
        # Verify
        assert stats['total_present'] == expected_present, \
            f"Total present {stats['total_present']} doesn't match expected {expected_present}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=30))
def test_statistics_absent_calculation(records):
    """
    Feature: face-attendance-system, Property 15: Statistics calculation correctness
    Validates: Requirements 4.3
    
    For any student, total_absent should equal total_days - total_present
    """
    # Setup
    temp_db = create_temp_db()
    try:
        repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=repo)
        
        # Insert all records
        inserted_records = []
        for record in records:
            try:
                repo.create(record)
                inserted_records.append(record)
            except ValueError:
                pass
        
        assume(len(inserted_records) > 0)
        
        # Pick a student that has records
        test_nis = inserted_records[0].nis
        
        # Define a date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get statistics
        stats = service.get_attendance_statistics(start_date, end_date, nis=test_nis)
        
        # Verify: total_absent = total_days - total_present
        expected_absent = stats['total_days'] - stats['total_present']
        assert stats['total_absent'] == expected_absent, \
            f"Total absent {stats['total_absent']} doesn't match expected {expected_absent}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=30))
def test_statistics_percentage_calculation(records):
    """
    Feature: face-attendance-system, Property 15: Statistics calculation correctness
    Validates: Requirements 4.3
    
    For any student, attendance_percentage should equal
    (total_present / total_days) * 100, rounded to 2 decimal places
    """
    # Setup
    temp_db = create_temp_db()
    try:
        repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=repo)
        
        # Insert all records
        inserted_records = []
        for record in records:
            try:
                repo.create(record)
                inserted_records.append(record)
            except ValueError:
                pass
        
        assume(len(inserted_records) > 0)
        
        # Pick a student that has records
        test_nis = inserted_records[0].nis
        
        # Define a date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get statistics
        stats = service.get_attendance_statistics(start_date, end_date, nis=test_nis)
        
        # Calculate expected percentage
        if stats['total_days'] > 0:
            expected_percentage = round((stats['total_present'] / stats['total_days']) * 100, 2)
        else:
            expected_percentage = 0.0
        
        # Verify
        assert stats['attendance_percentage'] == expected_percentage, \
            f"Attendance percentage {stats['attendance_percentage']} doesn't match expected {expected_percentage}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=30))
def test_statistics_percentage_range(records):
    """
    Feature: face-attendance-system, Property 15: Statistics calculation correctness
    Validates: Requirements 4.3
    
    For any student, attendance_percentage should be between 0 and 100 (inclusive)
    """
    # Setup
    temp_db = create_temp_db()
    try:
        repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=repo)
        
        # Insert all records
        inserted_records = []
        for record in records:
            try:
                repo.create(record)
                inserted_records.append(record)
            except ValueError:
                pass
        
        assume(len(inserted_records) > 0)
        
        # Pick a student that has records
        test_nis = inserted_records[0].nis
        
        # Define a date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get statistics
        stats = service.get_attendance_statistics(start_date, end_date, nis=test_nis)
        
        # Verify percentage is in valid range
        assert 0.0 <= stats['attendance_percentage'] <= 100.0, \
            f"Attendance percentage {stats['attendance_percentage']} is outside valid range [0, 100]"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)
