"""Property-based test for duplicate attendance detection

Feature: face-attendance-system, Property 10: Duplicate attendance detection
Validates: Requirements 3.3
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


class TestDuplicateAttendanceDetection:
    """
    Property 10: Duplicate attendance detection
    
    For any student and date, the Attendance Logging System should correctly identify
    if attendance was already recorded.
    
    This test verifies that the system prevents duplicate attendance records
    for the same student on the same day.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_duplicate_detection_when_exists(self, student, test_date):
        """
        Test that is_duplicate_attendance returns True when attendance exists.
        
        Property: For any student and date where attendance already exists,
        is_duplicate_attendance should return True.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Mock attendance_repo.exists to return True (attendance exists)
        attendance_repo.exists.return_value = True
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Call is_duplicate_attendance
        result = service.is_duplicate_attendance(student.nis, test_date)
        
        # Property verification: Should return True when attendance exists
        assert result is True, \
            f"Expected True for duplicate attendance, but got {result}"
        
        # Verify the repository was called with correct parameters
        attendance_repo.exists.assert_called_once_with(student.nis, test_date)
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_no_duplicate_when_not_exists(self, student, test_date):
        """
        Test that is_duplicate_attendance returns False when attendance doesn't exist.
        
        Property: For any student and date where attendance doesn't exist,
        is_duplicate_attendance should return False.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Mock attendance_repo.exists to return False (no attendance)
        attendance_repo.exists.return_value = False
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Call is_duplicate_attendance
        result = service.is_duplicate_attendance(student.nis, test_date)
        
        # Property verification: Should return False when no attendance exists
        assert result is False, \
            f"Expected False for no duplicate, but got {result}"
        
        # Verify the repository was called with correct parameters
        attendance_repo.exists.assert_called_once_with(student.nis, test_date)
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy()
    )
    def test_duplicate_detection_uses_today_by_default(self, student):
        """
        Test that is_duplicate_attendance uses today's date when no date is provided.
        
        Property: For any student when no date is specified,
        is_duplicate_attendance should check against today's date.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Mock attendance_repo.exists
        attendance_repo.exists.return_value = False
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Call is_duplicate_attendance without date parameter
        today = date.today()
        result = service.is_duplicate_attendance(student.nis)
        
        # Property verification: Should use today's date
        attendance_repo.exists.assert_called_once_with(student.nis, today)
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_mark_attendance_prevents_duplicate(self, student, test_date):
        """
        Test that mark_attendance prevents creating duplicate attendance.
        
        Property: For any student and date where attendance already exists,
        mark_attendance should fail and not create a new record.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Mock attendance exists
        attendance_repo.exists.return_value = True
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # Call mark_attendance
        success, message = service.mark_attendance(student.nis)
        
        # Property verification: Should fail when duplicate exists
        assert success is False, \
            f"Expected mark_attendance to fail for duplicate, but got success={success}"
        
        assert "already recorded" in message.lower(), \
            f"Expected 'already recorded' in message, but got: {message}"
        
        # Verify create was NOT called (duplicate prevented)
        attendance_repo.create.assert_not_called()
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        test_date=date_strategy()
    )
    def test_mark_attendance_succeeds_when_no_duplicate(self, student, test_date):
        """
        Test that mark_attendance succeeds when no duplicate exists.
        
        Property: For any student and date where attendance doesn't exist,
        mark_attendance should succeed and create a new record.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Mock no attendance exists
        attendance_repo.exists.return_value = False
        attendance_repo.create.return_value = 1  # Success
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.student_cache = {student.nis: student}
        
        # Call mark_attendance
        success, message = service.mark_attendance(student.nis)
        
        # Property verification: Should succeed when no duplicate
        assert success is True, \
            f"Expected mark_attendance to succeed, but got success={success}, message={message}"
        
        # Verify create WAS called
        attendance_repo.create.assert_called_once()
    
    @settings(max_examples=100, deadline=None)
    @given(
        student=student_strategy(),
        date1=date_strategy(),
        date2=date_strategy()
    )
    def test_different_dates_not_considered_duplicate(self, student, date1, date2):
        """
        Test that attendance on different dates is not considered duplicate.
        
        Property: For any student and two different dates,
        attendance on one date should not prevent attendance on another date.
        """
        # Ensure dates are different
        assume(date1 != date2)
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Mock: attendance exists on date1 but not date2
        def mock_exists(nis, check_date):
            return check_date == date1
        
        attendance_repo.exists.side_effect = mock_exists
        
        # Check date1 (should be duplicate)
        result1 = service.is_duplicate_attendance(student.nis, date1)
        assert result1 is True, "Should detect duplicate on date1"
        
        # Check date2 (should NOT be duplicate)
        result2 = service.is_duplicate_attendance(student.nis, date2)
        assert result2 is False, "Should NOT detect duplicate on date2"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student1=student_strategy(),
        student2=student_strategy(),
        test_date=date_strategy()
    )
    def test_different_students_not_considered_duplicate(self, student1, student2, test_date):
        """
        Test that attendance for different students on same date is not duplicate.
        
        Property: For any two different students and the same date,
        attendance for one student should not prevent attendance for another student.
        """
        # Ensure students are different
        assume(student1.nis != student2.nis)
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup the service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Mock: attendance exists for student1 but not student2
        def mock_exists(nis, check_date):
            return nis == student1.nis and check_date == test_date
        
        attendance_repo.exists.side_effect = mock_exists
        
        # Check student1 (should be duplicate)
        result1 = service.is_duplicate_attendance(student1.nis, test_date)
        assert result1 is True, "Should detect duplicate for student1"
        
        # Check student2 (should NOT be duplicate)
        result2 = service.is_duplicate_attendance(student2.nis, test_date)
        assert result2 is False, "Should NOT detect duplicate for student2"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
