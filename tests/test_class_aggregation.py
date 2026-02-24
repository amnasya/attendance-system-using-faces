"""Property-based tests for class aggregation correctness

Feature: face-attendance-system, Property 31: Class aggregation correctness
Validates: Requirements 10.3
"""
import pytest
import tempfile
import os
from datetime import date, time, timedelta, datetime
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path

from src.models.attendance import Attendance
from src.models.student import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.services.reporting_service import ReportingService


def create_temp_db():
    """Create a temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database schema
    from src.utils.init_db import create_database
    create_database(path)
    
    return path


@st.composite
def student_strategy(draw):
    """Generate random valid student"""
    nis = draw(st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    name = draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'Zs'))))
    class_name = draw(st.sampled_from(['10A', '10B', '11A', '11B', '12A', '12B']))
    
    return Student(
        nis=nis,
        name=name,
        class_name=class_name,
        registered_date=datetime.now(),
        num_encodings=10
    )


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=20, unique_by=lambda s: s.nis))
def test_class_aggregation_includes_only_class_students(students):
    """
    Feature: face-attendance-system, Property 31: Class aggregation correctness
    Validates: Requirements 10.3
    
    For any class filter, the aggregated statistics should include only
    students from that class
    """
    # Setup
    temp_db = create_temp_db()
    try:
        student_repo = StudentRepository(temp_db)
        attendance_repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
        
        # Insert all students
        for student in students:
            try:
                student_repo.create(student)
            except ValueError:
                pass
        
        assume(len(students) > 0)
        
        # Pick a class to aggregate
        test_class = students[0].class_name
        
        # Define date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get class aggregation
        aggregation = service.get_class_aggregation(start_date, end_date, test_class)
        
        # Verify: all students in aggregation are from the specified class
        for student_stat in aggregation['students']:
            assert student_stat['class_name'] == test_class, \
                f"Student {student_stat['nis']} has class {student_stat['class_name']}, expected {test_class}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=20, unique_by=lambda s: s.nis))
def test_class_aggregation_student_count(students):
    """
    Feature: face-attendance-system, Property 31: Class aggregation correctness
    Validates: Requirements 10.3
    
    For any class, the total_students count should equal the number of
    students in that class
    """
    # Setup
    temp_db = create_temp_db()
    try:
        student_repo = StudentRepository(temp_db)
        attendance_repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
        
        # Insert all students
        for student in students:
            try:
                student_repo.create(student)
            except ValueError:
                pass
        
        assume(len(students) > 0)
        
        # Pick a class to aggregate
        test_class = students[0].class_name
        
        # Count expected students in class
        expected_count = sum(1 for s in students if s.class_name == test_class)
        
        # Define date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get class aggregation
        aggregation = service.get_class_aggregation(start_date, end_date, test_class)
        
        # Verify: total_students matches expected count
        assert aggregation['total_students'] == expected_count, \
            f"Total students {aggregation['total_students']} != expected {expected_count}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=20, unique_by=lambda s: s.nis))
def test_class_aggregation_totals_sum(students):
    """
    Feature: face-attendance-system, Property 31: Class aggregation correctness
    Validates: Requirements 10.3
    
    For any class, total_present should equal the sum of all students'
    total_present, and same for total_absent
    """
    # Setup
    temp_db = create_temp_db()
    try:
        student_repo = StudentRepository(temp_db)
        attendance_repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
        
        # Insert all students
        for student in students:
            try:
                student_repo.create(student)
            except ValueError:
                pass
        
        assume(len(students) > 0)
        
        # Pick a class to aggregate
        test_class = students[0].class_name
        
        # Define date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get class aggregation
        aggregation = service.get_class_aggregation(start_date, end_date, test_class)
        
        # Calculate expected totals from student stats
        expected_present = sum(s['total_present'] for s in aggregation['students'])
        expected_absent = sum(s['total_absent'] for s in aggregation['students'])
        
        # Verify: aggregated totals match sum of individual students
        assert aggregation['total_present'] == expected_present, \
            f"Total present {aggregation['total_present']} != sum {expected_present}"
        assert aggregation['total_absent'] == expected_absent, \
            f"Total absent {aggregation['total_absent']} != sum {expected_absent}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=20, unique_by=lambda s: s.nis))
def test_class_aggregation_average_percentage(students):
    """
    Feature: face-attendance-system, Property 31: Class aggregation correctness
    Validates: Requirements 10.3
    
    For any class, average_attendance_percentage should equal the average
    of all students' attendance_percentage
    """
    # Setup
    temp_db = create_temp_db()
    try:
        student_repo = StudentRepository(temp_db)
        attendance_repo = AttendanceRepository(temp_db)
        service = ReportingService(attendance_repo=attendance_repo, student_repo=student_repo)
        
        # Insert all students
        for student in students:
            try:
                student_repo.create(student)
            except ValueError:
                pass
        
        assume(len(students) > 0)
        
        # Pick a class to aggregate
        test_class = students[0].class_name
        
        # Define date range
        start_date = date.today() - timedelta(days=30)
        end_date = date.today()
        
        # Get class aggregation
        aggregation = service.get_class_aggregation(start_date, end_date, test_class)
        
        # Calculate expected average from student stats
        if len(aggregation['students']) > 0:
            expected_avg = sum(s['attendance_percentage'] for s in aggregation['students']) / len(aggregation['students'])
            expected_avg = round(expected_avg, 2)
        else:
            expected_avg = 0.0
        
        # Verify: average percentage matches expected
        assert aggregation['average_attendance_percentage'] == expected_avg, \
            f"Average percentage {aggregation['average_attendance_percentage']} != expected {expected_avg}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)
