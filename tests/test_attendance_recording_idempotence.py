"""Property-based test for attendance recording idempotence

Feature: face-attendance-system, Property 11: Attendance recording idempotence
Validates: Requirements 3.4, 5.3
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock
from datetime import date, datetime, time as dt_time

from src.services.recognition_service import RecognitionService
from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.face_utils import FaceDetector


# Custom strategies for generating test data
@st.composite
def student_nis_strategy(draw):
    """Generate valid student NIS (5-10 digits)"""
    length = draw(st.integers(min_value=5, max_value=10))
    return ''.join([str(draw(st.integers(min_value=0, max_value=9))) for _ in range(length)])


@st.composite
def student_strategy(draw):
    """Generate random valid student data"""
    nis = draw(student_nis_strategy())
    name = draw(st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=('Lu', 'Ll'), min_codepoint=65, max_codepoint=122)))
    class_name = draw(st.sampled_from(['10A', '10B', '10C', '11A', '11B', '11C', '12A', '12B', '12C']))
    num_encodings = draw(st.integers(min_value=1, max_value=10))
    return Student(nis=nis, name=name, class_name=class_name, num_encodings=num_encodings)


@st.composite
def date_strategy(draw):
    """Generate a random date"""
    year = draw(st.integers(min_value=2020, max_value=2025))
    month = draw(st.integers(min_value=1, max_value=12))
    day = draw(st.integers(min_value=1, max_value=28))  # Safe for all months
    return date(year, month, day)


class TestAttendanceRecordingIdempotence:
    """
    Property 11: Attendance recording idempotence
    
    For any student on a given date, recording attendance multiple times should result
    in exactly one attendance record (idempotence property).
    
    This test verifies that the system enforces the "one attendance per student per day"
    rule, ensuring that repeated attempts to mark attendance don't create duplicates.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy(),
        num_attempts=st.integers(min_value=2, max_value=10)
    )
    def test_multiple_mark_attendance_creates_only_one_record(self, student, test_date, num_attempts):
        """
        Test that calling mark_attendance multiple times for the same student and date
        results in only one attendance record being created.
        
        Property: For any student, date, and number of attempts >= 2,
        only the first mark_attendance call should succeed, and subsequent calls should fail.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Track attendance creation attempts
        create_call_count = 0
        
        def mock_exists(nis, check_date):
            """Return True after first attendance is created"""
            return create_call_count > 0
        
        def mock_create(attendance):
            """Track creation attempts"""
            nonlocal create_call_count
            create_call_count += 1
            return create_call_count  # Return ID
        
        attendance_repo.exists.side_effect = mock_exists
        attendance_repo.create.side_effect = mock_create
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # Attempt to mark attendance multiple times
        results = []
        for _ in range(num_attempts):
            success, message = service.mark_attendance(student.nis)
            results.append((success, message))
        
        # Property verification: Only first attempt should succeed
        assert results[0][0] is True, \
            f"First mark_attendance should succeed, but got: {results[0]}"
        
        # All subsequent attempts should fail
        for i in range(1, num_attempts):
            assert results[i][0] is False, \
                f"Attempt {i+1} should fail (duplicate), but got: {results[i]}"
            assert "already recorded" in results[i][1].lower(), \
                f"Failure message should mention 'already recorded', but got: {results[i][1]}"
        
        # Verify only ONE attendance record was created
        assert create_call_count == 1, \
            f"Expected exactly 1 attendance record, but {create_call_count} were created"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_idempotence_with_database_constraint(self, student, test_date):
        """
        Test that even if mark_attendance is called multiple times,
        the database constraint prevents duplicate records.
        
        Property: For any student and date, the database UNIQUE constraint
        should prevent duplicate attendance records even if called multiple times.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Simulate database behavior: first create succeeds, second raises ValueError
        create_attempts = []
        
        def mock_create(attendance):
            """Simulate database UNIQUE constraint"""
            create_attempts.append(attendance)
            if len(create_attempts) == 1:
                return 1  # First attempt succeeds
            else:
                # Second attempt violates UNIQUE constraint
                raise ValueError(f"Attendance already recorded for student {attendance.nis} on {attendance.date}")
        
        # First call: no duplicate exists
        # Second call: duplicate exists (after first was created)
        attendance_repo.exists.side_effect = [False, True]
        attendance_repo.create.side_effect = mock_create
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # First attempt
        success1, message1 = service.mark_attendance(student.nis)
        
        # Second attempt
        success2, message2 = service.mark_attendance(student.nis)
        
        # Property verification
        assert success1 is True, "First attempt should succeed"
        assert success2 is False, "Second attempt should fail (duplicate detected)"
        
        # Only one create should have been attempted (second is prevented by exists check)
        assert len(create_attempts) == 1, \
            f"Expected 1 create attempt, but got {len(create_attempts)}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_idempotence_per_date_not_across_dates(self, student, test_date):
        """
        Test that idempotence is enforced per date, not across dates.
        
        Property: For any student, attendance is idempotent per date.
        Since mark_attendance always uses today's date, we verify that
        the system correctly tracks attendance per date through the repository.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Track which dates have attendance
        recorded_dates = set()
        
        def mock_exists(nis, check_date):
            """Check if attendance exists for this date"""
            return check_date in recorded_dates
        
        def mock_create(attendance):
            """Record attendance for this date"""
            recorded_dates.add(attendance.date)
            return len(recorded_dates)
        
        attendance_repo.exists.side_effect = mock_exists
        attendance_repo.create.side_effect = mock_create
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # Mark attendance (uses today's date internally)
        success1, _ = service.mark_attendance(student.nis)
        
        # Mark attendance again on same date (should fail - idempotent)
        success1_dup, _ = service.mark_attendance(student.nis)
        
        # Property verification
        assert success1 is True, "First attendance should succeed"
        assert success1_dup is False, "Duplicate attendance on same date should fail"
        
        # Should have exactly 1 record
        assert len(recorded_dates) == 1, \
            f"Expected 1 attendance record, but got {len(recorded_dates)}"
        
        # Verify the date used is today
        assert date.today() in recorded_dates, \
            "Attendance should be recorded for today's date"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student1=student_strategy(),
        student2=student_strategy(),
        test_date=date_strategy()
    )
    def test_idempotence_per_student_not_across_students(self, student1, student2, test_date):
        """
        Test that idempotence is enforced per student, not across students.
        
        Property: For any two different students and the same date,
        each student can have their own attendance record (not globally idempotent).
        """
        # Ensure students are different
        assume(student1.nis != student2.nis)
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Track which (student, date) pairs have attendance
        recorded_pairs = set()
        
        def mock_exists(nis, check_date):
            """Check if attendance exists for this student-date pair"""
            return (nis, check_date) in recorded_pairs
        
        def mock_create(attendance):
            """Record attendance for this student-date pair"""
            recorded_pairs.add((attendance.nis, attendance.date))
            return len(recorded_pairs)
        
        attendance_repo.exists.side_effect = mock_exists
        attendance_repo.create.side_effect = mock_create
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {
            student1.nis: student1,
            student2.nis: student2
        }
        
        # Mark attendance for student1 (should succeed)
        success1, _ = service.mark_attendance(student1.nis)
        
        # Mark attendance for student1 again (should fail - idempotent)
        success1_dup, _ = service.mark_attendance(student1.nis)
        
        # Mark attendance for student2 (should succeed - different student)
        success2, _ = service.mark_attendance(student2.nis)
        
        # Mark attendance for student2 again (should fail - idempotent)
        success2_dup, _ = service.mark_attendance(student2.nis)
        
        # Property verification
        assert success1 is True, "First attendance for student1 should succeed"
        assert success1_dup is False, "Duplicate attendance for student1 should fail"
        assert success2 is True, "First attendance for student2 should succeed"
        assert success2_dup is False, "Duplicate attendance for student2 should fail"
        
        # Should have exactly 2 records (one per student)
        assert len(recorded_pairs) == 2, \
            f"Expected 2 attendance records (one per student), but got {len(recorded_pairs)}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy(),
        num_concurrent_attempts=st.integers(min_value=2, max_value=5)
    )
    def test_idempotence_with_concurrent_attempts(self, student, test_date, num_concurrent_attempts):
        """
        Test that idempotence is maintained even with concurrent-like attempts.
        
        Property: For any student, date, and number of concurrent attempts,
        only one attendance record should be created (simulating race conditions).
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Simulate concurrent behavior: all checks happen before any creates
        # This tests if the system handles race conditions properly
        
        created_count = 0
        
        def mock_exists(nis, check_date):
            """Initially returns False for all concurrent checks"""
            # In real concurrent scenario, all threads might check before any creates
            return created_count > 0
        
        def mock_create(attendance):
            """Only first create succeeds, rest raise ValueError"""
            nonlocal created_count
            if created_count == 0:
                created_count += 1
                return 1
            else:
                # Simulate database UNIQUE constraint violation
                raise ValueError(f"Attendance already recorded for student {attendance.nis} on {attendance.date}")
        
        attendance_repo.exists.side_effect = mock_exists
        attendance_repo.create.side_effect = mock_create
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # Simulate concurrent attempts
        success_count = 0
        failure_count = 0
        
        for _ in range(num_concurrent_attempts):
            try:
                success, message = service.mark_attendance(student.nis)
                if success:
                    success_count += 1
                else:
                    failure_count += 1
            except ValueError:
                # Database constraint violation
                failure_count += 1
        
        # Property verification: Only one should succeed
        assert success_count == 1, \
            f"Expected exactly 1 successful attendance, but got {success_count}"
        
        assert failure_count == num_concurrent_attempts - 1, \
            f"Expected {num_concurrent_attempts - 1} failures, but got {failure_count}"
        
        # Only one record should be created
        assert created_count == 1, \
            f"Expected exactly 1 attendance record, but {created_count} were created"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
