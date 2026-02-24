"""Property-based test for correct student identification

Feature: face-attendance-system, Property 6: Correct student identification
Validates: Requirements 2.4
"""

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock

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
    num_students = draw(st.integers(min_value=2, max_value=10))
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


class TestCorrectStudentIdentification:
    """
    Property 6: Correct student identification
    
    For any face encoding that matches a stored encoding above the confidence threshold,
    the Recognition Module should return the correct student name and NIS.
    
    This test verifies that when a match is found with sufficient confidence,
    the system correctly identifies which student it belongs to.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_correct_identification_above_threshold(self, students_and_encodings, test_encoding):
        """
        Test that when a face encoding matches above the confidence threshold,
        the correct student NIS is returned.
        
        Property: For any face encoding that produces a match with confidence >= 90%,
        the returned NIS should correspond to the student whose encoding was matched.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) >= 2)
        
        # Pick a random student to be the "correct" match
        target_nis = list(students_dict.keys())[0]
        target_student = students_dict[target_nis]
        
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
        
        # Calculate total encodings and find target student's position
        all_nis_list = []
        for nis, encodings in encodings_dict.items():
            for _ in encodings:
                all_nis_list.append(nis)
        
        # Find indices where target student's encodings are
        target_indices = [i for i, nis in enumerate(all_nis_list) if nis == target_nis]
        assume(len(target_indices) > 0)
        
        # Mock face_distance to return low distance (high confidence) for target student
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances where target student has best match"""
            distances = np.ones(len(known_encodings_list)) * 0.5  # Default medium distance
            
            # Set very low distance (high confidence) for target student's first encoding
            if len(target_indices) > 0:
                distances[target_indices[0]] = 0.05  # Distance of 0.05 = confidence of 0.95 (above 0.9 threshold)
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return the correct student's NIS
        assert result == target_nis, \
            f"Expected to identify student {target_nis} ({target_student.name}), but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_best_match_selected_when_multiple_above_threshold(self, students_and_encodings, test_encoding):
        """
        Test that when multiple students have matches above threshold,
        the student with the BEST (lowest distance) match is selected.
        
        Property: For any face encoding that matches multiple students above threshold,
        the returned NIS should be the student with the highest confidence (lowest distance).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Need at least 2 students
        assume(len(students_dict) >= 2)
        
        # Pick two students - one will have better match than the other
        student_nis_list = list(students_dict.keys())
        best_match_nis = student_nis_list[0]
        second_match_nis = student_nis_list[1]
        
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
        
        # Build NIS list for all encodings
        all_nis_list = []
        for nis, encodings in encodings_dict.items():
            for _ in encodings:
                all_nis_list.append(nis)
        
        # Find indices for our two students
        best_match_indices = [i for i, nis in enumerate(all_nis_list) if nis == best_match_nis]
        second_match_indices = [i for i, nis in enumerate(all_nis_list) if nis == second_match_nis]
        
        assume(len(best_match_indices) > 0 and len(second_match_indices) > 0)
        
        # Mock face_distance to return both above threshold, but best_match is better
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances where both students match, but one is better"""
            distances = np.ones(len(known_encodings_list)) * 0.8  # Default poor match
            
            # Second match: above threshold but not best (distance 0.08 = confidence 0.92)
            for idx in second_match_indices:
                distances[idx] = 0.08
            
            # Best match: above threshold and better (distance 0.03 = confidence 0.97)
            for idx in best_match_indices:
                distances[idx] = 0.03
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return the BEST match, not just any match above threshold
        assert result == best_match_nis, \
            f"Expected to identify best match {best_match_nis}, but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_no_identification_below_threshold(self, students_and_encodings, test_encoding):
        """
        Test that when all matches are below the confidence threshold,
        no student is identified (returns None).
        
        Property: For any face encoding where all matches have confidence < 90%,
        the system should return None (no identification).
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
        
        # Mock face_distance to return all distances above threshold
        # (distance > 0.1 means confidence < 0.9)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances where all matches are below confidence threshold"""
            # All distances between 0.15 and 0.5 (confidence between 0.85 and 0.5)
            return np.random.uniform(0.15, 0.5, size=len(known_encodings_list))
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return None when no match above threshold
        assert result is None, \
            f"Expected None (no identification) when all matches below threshold, but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_identification_at_exact_threshold(self, students_and_encodings, test_encoding):
        """
        Test that a match at exactly the confidence threshold (90%) is accepted.
        
        Property: For any face encoding with confidence exactly equal to 90%,
        the system should identify the student (threshold is inclusive).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
        # Pick a student to match
        target_nis = list(students_dict.keys())[0]
        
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
        
        # Build NIS list
        all_nis_list = []
        for nis, encodings in encodings_dict.items():
            for _ in encodings:
                all_nis_list.append(nis)
        
        # Find target indices
        target_indices = [i for i, nis in enumerate(all_nis_list) if nis == target_nis]
        assume(len(target_indices) > 0)
        
        # Mock face_distance to return exactly 0.1 (confidence = 0.9) for target
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distance of exactly 0.1 for target (confidence = 0.9)"""
            distances = np.ones(len(known_encodings_list)) * 0.5  # Default
            
            # Set exactly 0.1 for target (confidence = 1.0 - 0.1 = 0.9)
            for idx in target_indices:
                distances[idx] = 0.1
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should identify student at exact threshold
        assert result == target_nis, \
            f"Expected to identify student {target_nis} at exact threshold (confidence=0.9), but got {result}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
