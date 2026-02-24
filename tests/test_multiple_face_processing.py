"""Property-based test for multiple face processing

Feature: face-attendance-system, Property 19: Multiple face processing
Validates: Requirements 5.5
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, MagicMock
from datetime import date, datetime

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
    return Student(
        nis=nis, 
        name=name, 
        class_name=class_name, 
        registered_date=datetime.now(),
        num_encodings=num_encodings
    )


@st.composite
def face_location_strategy(draw):
    """Generate a random face location (top, right, bottom, left)"""
    # Generate coordinates ensuring bottom > top and right > left
    top = draw(st.integers(min_value=0, max_value=500))
    left = draw(st.integers(min_value=0, max_value=500))
    height = draw(st.integers(min_value=50, max_value=200))
    width = draw(st.integers(min_value=50, max_value=200))
    
    bottom = top + height
    right = left + width
    
    return (top, right, bottom, left)


@st.composite
def face_encoding_strategy(draw):
    """Generate a random face encoding (128-dimensional vector)"""
    encoding = draw(st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=128,
        max_size=128
    ))
    return np.array(encoding)


class TestMultipleFaceProcessing:
    """
    Property 19: Multiple face processing
    
    For any frame containing multiple faces, each face should be processed 
    independently and all recognized students should have attendance recorded.
    
    This test verifies that the system can handle multiple faces in a single
    frame and process each one correctly.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        students=st.lists(student_strategy(), min_size=2, max_size=5, unique_by=lambda s: s.nis),
        num_faces=st.integers(min_value=2, max_value=5)
    )
    def test_multiple_faces_processed_independently(self, students, num_faces):
        """
        Test that multiple faces in a frame are processed independently.
        
        Property: For any frame with multiple faces, each face should be
        detected, recognized, and processed independently.
        """
        # Ensure we have enough students for the number of faces
        assume(len(students) >= num_faces)
        
        # Select subset of students for this test
        test_students = students[:num_faces]
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup mock face detector
        # Generate unique face locations for each face
        face_locations = [
            (i * 100, (i + 1) * 100, (i + 1) * 100, i * 100)
            for i in range(num_faces)
        ]
        face_detector.detect_faces.return_value = face_locations
        
        # Generate unique encodings for each student
        face_encodings = [np.random.rand(128) for _ in range(num_faces)]
        face_detector.generate_encodings_batch.return_value = face_encodings
        
        # Mock face distance calculation to return low distance for matching student
        def mock_face_distance(known_encodings, test_encoding):
            # Return low distance (high confidence) for the matching encoding
            distances = []
            for known_enc in known_encodings:
                # Calculate actual distance
                dist = np.linalg.norm(known_enc - test_encoding)
                distances.append(dist)
            return np.array(distances)
        
        face_detector.face_distance = mock_face_distance
        
        # Mock attendance repository
        attendance_repo.exists.return_value = False  # No duplicates
        attendance_repo.create.return_value = 1  # Success
        
        # Setup recognition service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Setup known encodings and student cache
        service.known_encodings = {
            student.nis: [face_encodings[i]]
            for i, student in enumerate(test_students)
        }
        service.student_cache = {
            student.nis: student
            for student in test_students
        }
        
        # Create a mock frame
        mock_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Process the frame
        results = service.process_frame(mock_frame)
        
        # Property verification: Should process all faces
        assert len(results) == num_faces, \
            f"Expected {num_faces} faces to be processed, but got {len(results)}"
        
        # Property verification: Each face should be processed independently
        # (each should have a result with name and location)
        for i, result in enumerate(results):
            student_name, face_location, attendance_marked = result
            
            # Verify face location matches
            assert face_location == face_locations[i], \
                f"Face location mismatch for face {i}"
            
            # Verify student was recognized (not "Unknown")
            assert student_name != "Unknown", \
                f"Face {i} should be recognized, but got 'Unknown'"
            
            # Verify student name matches one of our test students
            assert student_name in [s.name for s in test_students], \
                f"Student name '{student_name}' not in test students"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students=st.lists(student_strategy(), min_size=2, max_size=5, unique_by=lambda s: s.nis),
        num_faces=st.integers(min_value=2, max_value=5)
    )
    def test_all_recognized_students_get_attendance(self, students, num_faces):
        """
        Test that all recognized students in a frame get attendance recorded.
        
        Property: For any frame with multiple recognized faces, attendance
        should be recorded for all recognized students.
        """
        # Ensure we have enough students for the number of faces
        assume(len(students) >= num_faces)
        
        # Select subset of students for this test
        test_students = students[:num_faces]
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup mock face detector
        face_locations = [
            (i * 100, (i + 1) * 100, (i + 1) * 100, i * 100)
            for i in range(num_faces)
        ]
        face_detector.detect_faces.return_value = face_locations
        
        # Generate unique encodings for each student
        face_encodings = [np.random.rand(128) for _ in range(num_faces)]
        face_detector.generate_encodings_batch.return_value = face_encodings
        
        # Mock face distance to ensure recognition
        def mock_face_distance(known_encodings, test_encoding):
            distances = []
            for known_enc in known_encodings:
                dist = np.linalg.norm(known_enc - test_encoding)
                distances.append(dist)
            return np.array(distances)
        
        face_detector.face_distance = mock_face_distance
        
        # Mock attendance repository
        attendance_repo.exists.return_value = False  # No duplicates
        attendance_repo.create.return_value = 1  # Success
        
        # Setup recognition service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Setup known encodings and student cache
        service.known_encodings = {
            student.nis: [face_encodings[i]]
            for i, student in enumerate(test_students)
        }
        service.student_cache = {
            student.nis: student
            for student in test_students
        }
        
        # Create a mock frame
        mock_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Process the frame
        results = service.process_frame(mock_frame)
        
        # Property verification: All recognized students should have attendance marked
        recognized_count = sum(1 for name, _, _ in results if name != "Unknown")
        attendance_marked_count = sum(1 for _, _, marked in results if marked)
        
        # All recognized students should have attendance marked (assuming no duplicates)
        assert attendance_marked_count == recognized_count, \
            f"Expected {recognized_count} attendance records, but got {attendance_marked_count}"
        
        # Verify attendance.create was called for each recognized student
        assert attendance_repo.create.call_count == recognized_count, \
            f"Expected {recognized_count} calls to create attendance, but got {attendance_repo.create.call_count}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        known_students=st.lists(student_strategy(), min_size=2, max_size=4, unique_by=lambda s: s.nis),
        num_unknown_faces=st.integers(min_value=1, max_value=3)
    )
    def test_mixed_known_and_unknown_faces(self, known_students, num_unknown_faces):
        """
        Test processing of frames with both known and unknown faces.
        
        Property: For any frame with both known and unknown faces, known faces
        should be recognized and get attendance, while unknown faces should be
        marked as "Unknown" without attendance.
        """
        num_known = len(known_students)
        total_faces = num_known + num_unknown_faces
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup mock face detector
        face_locations = [
            (i * 100, (i + 1) * 100, (i + 1) * 100, i * 100)
            for i in range(total_faces)
        ]
        face_detector.detect_faces.return_value = face_locations
        
        # Generate encodings: known students + unknown faces
        known_encodings = [np.random.rand(128) for _ in range(num_known)]
        unknown_encodings = [np.random.rand(128) + 10.0 for _ in range(num_unknown_faces)]  # Very different
        all_encodings = known_encodings + unknown_encodings
        
        face_detector.generate_encodings_batch.return_value = all_encodings
        
        # Mock face distance
        def mock_face_distance(known_encs, test_encoding):
            distances = []
            for known_enc in known_encs:
                dist = np.linalg.norm(known_enc - test_encoding)
                distances.append(dist)
            return np.array(distances)
        
        face_detector.face_distance = mock_face_distance
        
        # Mock attendance repository
        attendance_repo.exists.return_value = False
        attendance_repo.create.return_value = 1
        
        # Setup recognition service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Setup known encodings and student cache (only for known students)
        service.known_encodings = {
            student.nis: [known_encodings[i]]
            for i, student in enumerate(known_students)
        }
        service.student_cache = {
            student.nis: student
            for student in known_students
        }
        
        # Create a mock frame
        mock_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Process the frame
        results = service.process_frame(mock_frame)
        
        # Property verification: Should process all faces
        assert len(results) == total_faces, \
            f"Expected {total_faces} faces to be processed, but got {len(results)}"
        
        # Count known and unknown results
        known_results = [r for r in results if r[0] != "Unknown"]
        unknown_results = [r for r in results if r[0] == "Unknown"]
        
        # Property verification: Known faces should be recognized
        assert len(known_results) == num_known, \
            f"Expected {num_known} known faces, but got {len(known_results)}"
        
        # Property verification: Unknown faces should be marked as "Unknown"
        assert len(unknown_results) == num_unknown_faces, \
            f"Expected {num_unknown_faces} unknown faces, but got {len(unknown_results)}"
        
        # Property verification: Only known faces should have attendance marked
        attendance_marked = sum(1 for _, _, marked in results if marked)
        assert attendance_marked == num_known, \
            f"Expected {num_known} attendance records, but got {attendance_marked}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students=st.lists(student_strategy(), min_size=2, max_size=5, unique_by=lambda s: s.nis)
    )
    def test_no_faces_returns_empty_results(self, students):
        """
        Test that frames with no faces return empty results.
        
        Property: For any frame with no detected faces, process_frame should
        return an empty list.
        """
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup mock face detector to return no faces
        face_detector.detect_faces.return_value = []
        
        # Setup recognition service
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Setup known encodings and student cache
        service.known_encodings = {student.nis: [np.random.rand(128)] for student in students}
        service.student_cache = {student.nis: student for student in students}
        
        # Create a mock frame
        mock_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Process the frame
        results = service.process_frame(mock_frame)
        
        # Property verification: Should return empty list
        assert len(results) == 0, \
            f"Expected empty results for frame with no faces, but got {len(results)} results"
        
        # Verify no attendance was created
        attendance_repo.create.assert_not_called()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
