"""Property-based tests for filter correctness in reporting service

Feature: face-attendance-system, Property 14: Filter correctness
Validates: Requirements 4.2
"""
import pytest
import tempfile
import os
from datetime import date, time, timedelta
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path

from src.models.attendance import Attendance
from src.repositories.attendance_repository import AttendanceRepository
from src.services.reporting_service import ReportingService


# Custom strategies for generating test data
@st.composite
def attendance_record_strategy(draw):
    """Generate random valid attendance record"""
    nis = draw(st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    student_name = draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'Zs'))))
    class_name = draw(st.sampled_from(['10A', '10B', '11A', '11B', '12A', '12B']))
    
    # Generate date within a reasonable range
    days_offset = draw(st.integers(min_value=0, max_value=365))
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
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_by_date(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and a specific date filter,
    all returned records should match that date exactly.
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
                # Skip duplicate records (same NIS and date)
                pass
        
        # Pick a date that exists in the records
        test_date = records[0].date
        
        # Apply filter
        filters = {'date': test_date}
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should have the specified date
        for record in filtered_records:
            assert record.date == test_date, \
                f"Record with date {record.date} returned when filtering for {test_date}"
    finally:
        # Cleanup
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_by_class(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and a class filter,
    all returned records should match that class exactly.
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
        
        # Pick a class that exists in the records
        test_class = records[0].class_name
        
        # Apply filter
        filters = {
            'start_date': date.today() - timedelta(days=365),
            'end_date': date.today(),
            'class_name': test_class
        }
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should have the specified class
        for record in filtered_records:
            assert record.class_name == test_class, \
                f"Record with class {record.class_name} returned when filtering for {test_class}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_by_nis(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and a NIS filter,
    all returned records should match that NIS exactly.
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
        
        # Pick a NIS that exists in the records
        test_nis = records[0].nis
        
        # Apply filter
        filters = {
            'start_date': date.today() - timedelta(days=365),
            'end_date': date.today(),
            'nis': test_nis
        }
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should have the specified NIS
        for record in filtered_records:
            assert record.nis == test_nis, \
                f"Record with NIS {record.nis} returned when filtering for {test_nis}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_by_student_name(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and a student name filter (partial match),
    all returned records should contain that name substring (case-insensitive).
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
        
        # Pick a name substring that exists in the records
        test_name = records[0].student_name
        # Use first 3 characters as search term (if available)
        search_term = test_name[:min(3, len(test_name))]
        
        assume(len(search_term) > 0)
        
        # Apply filter
        filters = {
            'start_date': date.today() - timedelta(days=365),
            'end_date': date.today(),
            'student_name': search_term
        }
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should contain the search term (case-insensitive)
        for record in filtered_records:
            assert search_term.lower() in record.student_name.lower(), \
                f"Record with name '{record.student_name}' returned when filtering for '{search_term}'"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_by_date_range(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and a date range filter,
    all returned records should fall within that date range (inclusive).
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
        start_date = date.today() - timedelta(days=180)
        end_date = date.today() - timedelta(days=90)
        
        # Apply filter
        filters = {
            'start_date': start_date,
            'end_date': end_date
        }
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should be within the date range
        for record in filtered_records:
            assert start_date <= record.date <= end_date, \
                f"Record with date {record.date} returned when filtering for range {start_date} to {end_date}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=100, deadline=None)
@given(records=st.lists(attendance_record_strategy(), min_size=1, max_size=50))
def test_filter_multiple_criteria(records):
    """
    Feature: face-attendance-system, Property 14: Filter correctness
    Validates: Requirements 4.2
    
    For any set of attendance records and multiple filter criteria,
    all returned records should match ALL specified criteria.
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
        
        # Pick criteria from first record
        test_class = records[0].class_name
        test_nis = records[0].nis
        
        # Apply multiple filters
        filters = {
            'start_date': date.today() - timedelta(days=365),
            'end_date': date.today(),
            'class_name': test_class,
            'nis': test_nis
        }
        filtered_records = service.search_attendance(filters)
        
        # Verify: all returned records should match ALL criteria
        for record in filtered_records:
            assert record.class_name == test_class, \
                f"Record with class {record.class_name} doesn't match filter {test_class}"
            assert record.nis == test_nis, \
                f"Record with NIS {record.nis} doesn't match filter {test_nis}"
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)
