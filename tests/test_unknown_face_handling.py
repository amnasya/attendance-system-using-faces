"""Property-based test for unknown face handling

Feature: face-attendance-system, Property 7: Unknown face handling
Validates: Requirements 2.5
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock
from datetime import date

from src.services.recognition_service import RecognitionService
from src.models.student import Student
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
def face_encoding_strategy(draw):
    """Generate a random face encoding (128-dimensional vector)"""
    # Use numpy random for efficiency
    seed = draw(st.integers(min_value=0, max_value=2**31-1))
    rng = np.random.RandomState(seed)
    encoding = rng.uniform(-1.0, 1.0, size=128)
    return encoding


@st.composite
def student_encodings_dict_strategy(draw):
    """Generate a dictionary of students with their face encodings"""
    num_students = draw(st.integers(min_value=1, max_value=10))
    students_dict = {}
    encodings_dict = {}
    
    for _ in range(num_students):
        student = draw(student_strategy())
        # Ensure unique NIS
        assume(student.nis not in students_dict)
        
        # Generate encodings for this student
        num_encodings = draw(st.integers(min_value=1, max_value=5))
        encodings = [draw(face_encoding_strategy()) for _ in range(num_encodings)]
        
        students_dict[student.nis] = student
        encodings_dict[student.nis] = encodings
    
    return students_dict, encodings_dict


class TestUnknownFaceHandling:
    """
    Property 7: Unknown face handling
    
    For any face encoding that does not match any stored encoding,
    the Recognition Module should return "Unknown" status and not create an attendance record.
    
    This test verifies that unrecognized faces are handled correctly without
    creating false attendance records.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_unknown_face_returns_none(self, students_and_encodings, test_encoding):
        """
        Test that when no match is found above threshold, recognize_face returns None.
        
        Property: For any face encoding that doesn't match any stored encoding
        above the confidence threshold, the system should return None.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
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
        service.known_encodings = encodings_dict
        service.student_cache = students_dict
        
        # Mock face_distance to return high distances (poor matches, below threshold)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return high distances for all encodings (no good match)"""
            # All distances > 0.1 means confidence < 0.9 (below threshold)
            return np.random.uniform(0.2, 0.8, size=len(known_encodings_list))
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return None for unknown face
        assert result is None, \
            f"Expected None for unknown face, but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_unknown_face_no_attendance_created(self, students_and_encodings, test_encoding):
        """
        Test that when recognize_face returns None (unknown face),
        mark_attendance is not called and no attendance record is created.
        
        Property: For any unknown face (recognize_face returns None),
        the attendance repository should not be called to create a record.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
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
        service.known_encodings = encodings_dict
        service.student_cache = students_dict
        
        # Mock face_distance to return high distances (no match)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return high distances for all encodings"""
            return np.random.uniform(0.2, 0.8, size=len(known_encodings_list))
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        nis = service.recognize_face(test_encoding)
        
        # Verify it returned None
        assert nis is None
        
        # If we try to mark attendance with None, it should fail gracefully
        # (In real usage, the caller checks if nis is None before calling mark_attendance)
        # But let's verify the behavior if someone tries anyway
        if nis is not None:
            # This shouldn't happen, but if it does, mark_attendance should handle it
            success, message = service.mark_attendance(nis)
            # Should fail because student doesn't exist
            assert not success
        
        # Property verification: attendance repository should not have been called
        # because recognize_face returned None
        attendance_repo.create.assert_not_called()
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_process_frame_unknown_face_marked_as_unknown(self, students_and_encodings, test_encoding):
        """
        Test that process_frame correctly labels unknown faces as "Unknown"
        and does not mark attendance for them.
        
        Property: For any frame containing an unknown face, process_frame should
        return ("Unknown", face_location, False) indicating no attendance was marked.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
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
        service.known_encodings = encodings_dict
        service.student_cache = students_dict
        
        # Create a mock frame
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        face_location = (100, 200, 300, 150)
        
        # Mock face detection and encoding
        face_detector.detect_faces.return_value = [face_location]
        face_detector.generate_encodings_batch.return_value = [test_encoding]
        
        # Mock face_distance to return high distances (no match)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return high distances for all encodings"""
            return np.random.uniform(0.2, 0.8, size=len(known_encodings_list))
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call process_frame
        results = service.process_frame(mock_frame)
        
        # Property verification: Should have one result
        assert len(results) == 1, f"Expected 1 result, got {len(results)}"
        
        name, location, attendance_marked = results[0]
        
        # Should be marked as "Unknown"
        assert name == "Unknown", f"Expected 'Unknown', got '{name}'"
        
        # Should have correct location
        assert location == face_location
        
        # Attendance should NOT be marked
        assert attendance_marked is False, "Attendance should not be marked for unknown face"
        
        # Attendance repository should not have been called
        attendance_repo.create.assert_not_called()
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_unknown_face_with_empty_database(self, students_and_encodings, test_encoding):
        """
        Test that when the database is empty (no known encodings),
        all faces are correctly identified as unknown.
        
        Property: For any face encoding when no students are registered,
        the system should return None (unknown).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup the service with EMPTY encodings
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.known_encodings = {}  # Empty database
        service.student_cache = {}
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return None when database is empty
        assert result is None, \
            f"Expected None for unknown face with empty database, but got {result}"
        
        # face_distance should not have been called (no encodings to compare)
        face_detector.face_distance.assert_not_called()
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_just_below_threshold_is_unknown(self, students_and_encodings, test_encoding):
        """
        Test that a match just below the confidence threshold (e.g., 89.9%)
        is treated as unknown.
        
        Property: For any face encoding with confidence just below 90%,
        the system should return None (unknown).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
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
        service.known_encodings = encodings_dict
        service.student_cache = students_dict
        
        # Mock face_distance to return distance just above 0.1
        # (distance 0.101 = confidence 0.899, just below 0.9 threshold)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances just above threshold"""
            # All distances slightly above 0.1 (confidence just below 0.9)
            return np.ones(len(known_encodings_list)) * 0.101
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return None when just below threshold
        assert result is None, \
            f"Expected None for face just below threshold (confidence=0.899), but got {result}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
