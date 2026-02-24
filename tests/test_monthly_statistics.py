"""Property-based tests for monthly statistics correctness

Feature: face-attendance-system, Property 30: Monthly statistics correctness
Validates: Requirements 10.1, 10.2
"""
import pytest
import tempfile
import os
import calendar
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
@given(students=st.lists(student_strategy(), min_size=1, max_size=10, unique_by=lambda s: s.nis))
def test_monthly_report_includes_all_students(students):
    """
    Feature: face-attendance-system, Property 30: Monthly statistics correctness
    Validates: Requirements 10.1, 10.2
    
    For any set of students, the monthly report should include all students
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
        
        # Generate monthly report for current month
        today = date.today()
        report = service.generate_monthly_report(today.month, today.year)
        
        # Verify: all students included
        report_nis_set = {r['nis'] for r in report}
        student_nis_set = {s.nis for s in students}
        
        assert report_nis_set == student_nis_set, \
            f"Report missing students: {student_nis_set - report_nis_set}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=10, unique_by=lambda s: s.nis))
def test_monthly_statistics_calculation(students):
    """
    Feature: face-attendance-system, Property 30: Monthly statistics correctness
    Validates: Requirements 10.1, 10.2
    
    For any student with attendance records, monthly statistics should be
    calculated correctly: total_present + total_absent = total_days_in_month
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
        
        # Add some attendance records for current month
        today = date.today()
        _, last_day = calendar.monthrange(today.year, today.month)
        
        for student in students[:min(3, len(students))]:  # Add records for first 3 students
            # Add attendance for first 5 days of month
            for day in range(1, min(6, last_day + 1)):
                try:
                    attendance = Attendance(
                        nis=student.nis,
                        student_name=student.name,
                        class_name=student.class_name,
                        date=date(today.year, today.month, day),
                        time=time(8, 0),
                        status="Present"
                    )
                    attendance_repo.create(attendance)
                except ValueError:
                    pass
        
        # Generate monthly report
        report = service.generate_monthly_report(today.month, today.year)
        
        # Verify: for each student, total_present + total_absent = total_days_in_month
        for student_report in report:
            total_present = student_report['total_present']
            total_absent = student_report['total_absent']
            
            assert total_present + total_absent == last_day, \
                f"Student {student_report['nis']}: present({total_present}) + absent({total_absent}) != {last_day}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=10, unique_by=lambda s: s.nis))
def test_monthly_percentage_calculation(students):
    """
    Feature: face-attendance-system, Property 30: Monthly statistics correctness
    Validates: Requirements 10.1, 10.2
    
    For any student, attendance_percentage should equal
    (total_present / total_days) * 100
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
        
        # Generate monthly report
        today = date.today()
        _, last_day = calendar.monthrange(today.year, today.month)
        report = service.generate_monthly_report(today.month, today.year)
        
        # Verify: percentage calculation is correct
        for student_report in report:
            total_present = student_report['total_present']
            total_absent = student_report['total_absent']
            percentage = student_report['attendance_percentage']
            
            total_days = total_present + total_absent
            expected_percentage = round((total_present / total_days * 100) if total_days > 0 else 0.0, 2)
            
            assert percentage == expected_percentage, \
                f"Student {student_report['nis']}: percentage {percentage} != expected {expected_percentage}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)


@settings(max_examples=50, deadline=None)
@given(students=st.lists(student_strategy(), min_size=1, max_size=10, unique_by=lambda s: s.nis))
def test_monthly_report_with_class_filter(students):
    """
    Feature: face-attendance-system, Property 30: Monthly statistics correctness
    Validates: Requirements 10.1, 10.2
    
    For any class filter, the monthly report should include only students
    from that class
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
        
        # Pick a class to filter by
        test_class = students[0].class_name
        
        # Generate monthly report with class filter
        today = date.today()
        report = service.generate_monthly_report(today.month, today.year, class_name=test_class)
        
        # Verify: all students in report are from the specified class
        for student_report in report:
            assert student_report['class_name'] == test_class, \
                f"Student {student_report['nis']} has class {student_report['class_name']}, expected {test_class}"
    
    finally:
        if os.path.exists(temp_db):
            os.unlink(temp_db)
