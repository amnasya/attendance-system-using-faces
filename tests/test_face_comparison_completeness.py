"""Property-based test for face comparison completeness

Feature: face-attendance-system, Property 5: Face comparison completeness
Validates: Requirements 2.3
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch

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
    # Face encodings are 128-dimensional vectors with values typically between -1 and 1
    # Use numpy random for efficiency instead of drawing each value individually
    seed = draw(st.integers(min_value=0, max_value=2**31-1))
    rng = np.random.RandomState(seed)
    encoding = rng.uniform(-1.0, 1.0, size=128)
    return encoding


@st.composite
def student_encodings_dict_strategy(draw):
    """Generate a dictionary of students with their face encodings"""
    num_students = draw(st.integers(min_value=1, max_value=10))  # Reduced from 20
    students_dict = {}
    encodings_dict = {}
    
    for _ in range(num_students):
        student = draw(student_strategy())
        # Ensure unique NIS
        assume(student.nis not in students_dict)
        
        # Generate encodings for this student
        num_encodings = draw(st.integers(min_value=1, max_value=5))  # Reduced from 10
        encodings = [draw(face_encoding_strategy()) for _ in range(num_encodings)]
        
        students_dict[student.nis] = student
        encodings_dict[student.nis] = encodings
    
    return students_dict, encodings_dict


class TestFaceComparisonCompleteness:
    """
    Property 5: Face comparison completeness
    
    For any detected face encoding, the Recognition Module should compare it 
    against all stored encodings in the database.
    
    This test verifies that the recognize_face method compares the input encoding
    against ALL known student encodings, not just a subset.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_face_comparison_against_all_students(self, students_and_encodings, test_encoding):
        """
        Test that face recognition compares against all stored student encodings.
        
        Property: For any face encoding and any set of known student encodings,
        the recognition service should compare against ALL encodings from ALL students.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students (edge case)
        assume(len(students_dict) > 0)
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup the service with known encodings
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.known_encodings = encodings_dict
        service.student_cache = students_dict
        
        # Calculate expected total number of encodings
        total_encodings = sum(len(encodings) for encodings in encodings_dict.values())
        
        # Track which encodings were compared
        compared_encodings_count = 0
        
        def mock_face_distance(known_encodings_list, test_enc):
            """Mock face_distance that tracks how many encodings were compared"""
            nonlocal compared_encodings_count
            compared_encodings_count = len(known_encodings_list)
            
            # Return random distances for each encoding
            return np.random.rand(len(known_encodings_list))
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: ALL encodings from ALL students should have been compared
        # The face_distance method should have been called once with all encodings
        assert face_detector.face_distance.call_count == 1, \
            f"Expected 1 call to face_distance, but got {face_detector.face_distance.call_count}"
        
        # Verify that all encodings were included in the comparison
        assert compared_encodings_count == total_encodings, \
            f"Not all encodings were compared. Expected {total_encodings}, got {compared_encodings_count}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_comparison_completeness_with_varying_distances(self, students_and_encodings, test_encoding):
        """
        Test that all students are compared even when some have very good matches.
        
        This ensures the system compares against ALL students to find the BEST match,
        not just the first good match.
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
        
        # Calculate expected total number of encodings
        total_encodings = sum(len(encodings) for encodings in encodings_dict.values())
        
        # Mock face_distance to return varying distances
        # Some encodings will have good matches, some poor
        def mock_face_distance(known_encodings_list, test_enc):
            """Return varying distances to simulate different match qualities"""
            num_encodings = len(known_encodings_list)
            
            # Create varying distances - some good, some poor
            distances = []
            for i in range(num_encodings):
                if i % 2 == 0:
                    # Good match (low distance)
                    distances.append(np.random.uniform(0.0, 0.2))
                else:
                    # Poor match (high distance)
                    distances.append(np.random.uniform(0.7, 1.0))
            
            return np.array(distances)
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: ALL encodings should have been compared in a single call
        # Even though some encodings had good matches
        assert face_detector.face_distance.call_count == 1, \
            f"Expected 1 call to face_distance, but got {face_detector.face_distance.call_count}. " \
            f"System should compare all encodings at once."
        
        # Verify the call included all encodings
        call_args = face_detector.face_distance.call_args
        if call_args:
            encodings_list = call_args[0][0]
            assert len(encodings_list) == total_encodings, \
                f"Expected {total_encodings} encodings in comparison, got {len(encodings_list)}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_empty_encodings_list_handled(self, students_and_encodings, test_encoding):
        """
        Test that the system handles the edge case of no known encodings gracefully.
        
        When there are no known encodings, the system should return None without crashing.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Create mock repositories
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        # Setup the service with NO known encodings
        service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        service.known_encodings = {}  # Empty encodings
        service.student_cache = {}
        
        # Call recognize_face with empty encodings
        result = service.recognize_face(test_encoding)
        
        # Should return None (no match possible)
        assert result is None
        
        # Should not call face_distance at all
        assert face_detector.face_distance.call_count == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
