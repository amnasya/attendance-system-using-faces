"""Property-based test for dashboard display completeness

Feature: face-attendance-system, Property 13: Dashboard display completeness
Validates: Requirements 4.1
"""
import pytest
from hypothesis import given, strategies as st, settings, HealthCheck
from datetime import date, time, datetime
from typing import List
import tempfile
import sqlite3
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
    
    # Generate time for today
    hour = draw(st.integers(min_value=7, max_value=16))
    minute = draw(st.integers(min_value=0, max_value=59))
    second = draw(st.integers(min_value=0, max_value=59))
    
    return Attendance(
        nis=nis.strip() or "12345",  # Ensure non-empty
        student_name=student_name.strip() or "Test Student",  # Ensure non-empty
        class_name=class_name,
        date=date.today(),
        time=time(hour, minute, second),
        status="Present"
    )


def create_test_reporting_service():
    """Create a reporting service with temporary database"""
    # Create temporary database
    temp_dir = tempfile.mkdtemp()
    db_path = Path(temp_dir) / "test_dashboard.db"
    
    # Initialize database
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute("""
        CREATE TABLE students (
            nis TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            num_encodings INTEGER DEFAULT 0
        )
    """)
    
    cursor.execute("""
        CREATE TABLE attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nis TEXT NOT NULL,
            student_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            date DATE NOT NULL,
            time TIME NOT NULL,
            status TEXT DEFAULT 'Present',
            UNIQUE(nis, date)
        )
    """)
    
    conn.commit()
    conn.close()
    
    # Create repositories with test database
    attendance_repo = AttendanceRepository(db_path=str(db_path))
    
    return ReportingService(attendance_repo=attendance_repo)


class TestDashboardDisplayCompleteness:
    """Test that dashboard displays all required fields for attendance records"""
    
    @given(st.lists(attendance_record_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_dashboard_display_includes_all_required_fields(self, attendance_records: List[Attendance]):
        """
        Property 13: Dashboard display completeness
        
        For any set of attendance records for the current date, 
        the dashboard rendering should include all required fields for each record.
        
        Required fields: nis, student_name, class_name, date, time, status
        """
        # Create fresh reporting service for this test
        reporting_service = create_test_reporting_service()
        
        # Store attendance records in database
        for record in attendance_records:
            try:
                reporting_service.attendance_repo.create(record)
            except ValueError:
                # Skip duplicate records (same NIS on same date)
                pass
        
        # Get daily attendance (simulating dashboard data retrieval)
        dashboard_data = reporting_service.get_daily_attendance(date.today())
        
        # Verify that all records have required fields
        assert len(dashboard_data) > 0, "Dashboard should have at least one record"
        
        for record_dict in dashboard_data:
            # Check all required fields are present
            assert 'nis' in record_dict, "Dashboard record must include 'nis' field"
            assert 'student_name' in record_dict, "Dashboard record must include 'student_name' field"
            assert 'class_name' in record_dict, "Dashboard record must include 'class_name' field"
            assert 'date' in record_dict, "Dashboard record must include 'date' field"
            assert 'time' in record_dict, "Dashboard record must include 'time' field"
            assert 'status' in record_dict, "Dashboard record must include 'status' field"
            
            # Check that fields are not empty
            assert record_dict['nis'], "NIS field must not be empty"
            assert record_dict['student_name'], "Student name field must not be empty"
            assert record_dict['class_name'], "Class name field must not be empty"
            assert record_dict['date'], "Date field must not be empty"
            assert record_dict['time'], "Time field must not be empty"
            assert record_dict['status'], "Status field must not be empty"
            
            # Verify status is valid
            assert record_dict['status'] in ['Present', 'Absent', 'Late'], \
                f"Status must be valid, got: {record_dict['status']}"
    
    @given(st.lists(attendance_record_strategy(), min_size=1, max_size=20))
    @settings(max_examples=100, deadline=None)
    def test_dashboard_returns_all_records_for_date(self, attendance_records: List[Attendance]):
        """
        Property: Dashboard completeness - all records returned
        
        For any set of attendance records for a date,
        the dashboard should return all records (no records should be missing).
        """
        # Create fresh reporting service for this test
        reporting_service = create_test_reporting_service()
        
        # Store attendance records and track unique ones
        unique_nis = set()
        for record in attendance_records:
            try:
                reporting_service.attendance_repo.create(record)
                unique_nis.add(record.nis)
            except ValueError:
                # Duplicate record (same NIS on same date) - skip
                pass
        
        # Get daily attendance
        dashboard_data = reporting_service.get_daily_attendance(date.today())
        
        # Verify count matches unique records stored
        assert len(dashboard_data) == len(unique_nis), \
            f"Dashboard should return all {len(unique_nis)} unique records, got {len(dashboard_data)}"
        
        # Verify all unique NIS values are present
        returned_nis = {record['nis'] for record in dashboard_data}
        assert returned_nis == unique_nis, \
            "Dashboard should return all unique student records"
    
    def test_dashboard_empty_state(self):
        """
        Test that dashboard handles empty state correctly
        (no attendance records for the day)
        """
        # Create fresh reporting service
        reporting_service = create_test_reporting_service()
        
        # Get daily attendance for today (should be empty)
        dashboard_data = reporting_service.get_daily_attendance(date.today())
        
        # Should return empty list, not None or error
        assert isinstance(dashboard_data, list), "Dashboard should return a list"
        assert len(dashboard_data) == 0, "Dashboard should return empty list when no records"
    
    def test_dashboard_only_returns_todays_records(self):
        """
        Test that dashboard only returns records for the current date,
        not records from other dates
        """
        from datetime import timedelta
        
        # Create fresh reporting service
        reporting_service = create_test_reporting_service()
        
        # Create records for today
        today_record = Attendance(
            nis="12345",
            student_name="Today Student",
            class_name="10A",
            date=date.today(),
            time=time(8, 0, 0),
            status="Present"
        )
        
        # Create record for yesterday
        yesterday_record = Attendance(
            nis="67890",
            student_name="Yesterday Student",
            class_name="10B",
            date=date.today() - timedelta(days=1),
            time=time(8, 0, 0),
            status="Present"
        )
        
        # Store both records
        reporting_service.attendance_repo.create(today_record)
        reporting_service.attendance_repo.create(yesterday_record)
        
        # Get today's attendance
        dashboard_data = reporting_service.get_daily_attendance(date.today())
        
        # Should only return today's record
        assert len(dashboard_data) == 1, "Dashboard should only return today's records"
        assert dashboard_data[0]['nis'] == "12345", "Should return today's record"
        assert dashboard_data[0]['student_name'] == "Today Student"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
