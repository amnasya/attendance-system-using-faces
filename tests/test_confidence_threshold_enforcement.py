"""Property-based test for confidence threshold enforcement

Feature: face-attendance-system, Property 17: Confidence threshold enforcement
Validates: Requirements 5.1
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


class TestConfidenceThresholdEnforcement:
    """
    Property 17: Confidence threshold enforcement
    
    For any face comparison result, matches with confidence below 90% should be rejected
    and not result in identification.
    
    This test verifies that the 90% confidence threshold is strictly enforced
    to prevent false positive identifications.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy(),
        confidence_below_threshold=st.floats(min_value=0.0, max_value=0.899)
    )
    def test_below_threshold_rejected(self, students_and_encodings, test_encoding, confidence_below_threshold):
        """
        Test that any match with confidence below 90% is rejected.
        
        Property: For any face encoding and any confidence value < 0.9,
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
        
        # Convert confidence to distance (distance = 1 - confidence)
        distance = 1.0 - confidence_below_threshold
        
        # Mock face_distance to return the specified distance
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances corresponding to below-threshold confidence"""
            return np.ones(len(known_encodings_list)) * distance
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should return None for confidence below threshold
        assert result is None, \
            f"Expected None for confidence {confidence_below_threshold:.3f} (below 0.9 threshold), but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy(),
        confidence_at_or_above_threshold=st.floats(min_value=0.9, max_value=1.0)
    )
    def test_at_or_above_threshold_accepted(self, students_and_encodings, test_encoding, confidence_at_or_above_threshold):
        """
        Test that any match with confidence >= 90% is accepted.
        
        Property: For any face encoding and any confidence value >= 0.9,
        the system should identify the student (return NIS).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
        # Pick a target student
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
        
        # Convert confidence to distance (distance = 1 - confidence)
        target_distance = 1.0 - confidence_at_or_above_threshold
        
        # Build NIS list
        all_nis_list = []
        for nis, encodings in encodings_dict.items():
            for _ in encodings:
                all_nis_list.append(nis)
        
        # Find target indices
        target_indices = [i for i, nis in enumerate(all_nis_list) if nis == target_nis]
        assume(len(target_indices) > 0)
        
        # Mock face_distance to return target distance for target student
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distances where target has specified confidence"""
            distances = np.ones(len(known_encodings_list)) * 0.5  # Default
            
            # Set target distance for target student
            for idx in target_indices:
                distances[idx] = target_distance
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should identify student for confidence at or above threshold
        assert result == target_nis, \
            f"Expected to identify student {target_nis} for confidence {confidence_at_or_above_threshold:.3f} (>= 0.9 threshold), but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_threshold_boundary_at_exactly_90_percent(self, students_and_encodings, test_encoding):
        """
        Test the exact boundary condition: confidence = 90.0%.
        
        Property: For any face encoding with confidence exactly equal to 0.9,
        the system should accept the match (threshold is inclusive).
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Skip if no students
        assume(len(students_dict) > 0)
        
        # Pick a target student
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
        
        # Mock face_distance to return exactly 0.1 (confidence = 0.9)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distance of exactly 0.1 for target"""
            distances = np.ones(len(known_encodings_list)) * 0.5  # Default
            
            # Set exactly 0.1 for target (confidence = 1.0 - 0.1 = 0.9)
            for idx in target_indices:
                distances[idx] = 0.1
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should accept at exact threshold
        assert result == target_nis, \
            f"Expected to identify student {target_nis} at exact threshold (confidence=0.9), but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_threshold_boundary_just_below_90_percent(self, students_and_encodings, test_encoding):
        """
        Test the boundary condition just below threshold: confidence = 89.99%.
        
        Property: For any face encoding with confidence just below 0.9,
        the system should reject the match.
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
        
        # Mock face_distance to return 0.1001 (confidence = 0.8999, just below 0.9)
        def mock_face_distance(known_encodings_list, test_enc):
            """Return distance just above 0.1"""
            return np.ones(len(known_encodings_list)) * 0.1001
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should reject just below threshold
        assert result is None, \
            f"Expected None for confidence just below threshold (0.8999), but got {result}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        students_and_encodings=student_encodings_dict_strategy(),
        test_encoding=face_encoding_strategy()
    )
    def test_multiple_students_only_above_threshold_identified(self, students_and_encodings, test_encoding):
        """
        Test that when multiple students have matches, only those above threshold
        are considered, and the best one is selected.
        
        Property: For any face encoding matching multiple students,
        only matches with confidence >= 0.9 should be considered for identification.
        """
        students_dict, encodings_dict = students_and_encodings
        
        # Need at least 3 students
        assume(len(students_dict) >= 3)
        
        student_nis_list = list(students_dict.keys())
        best_match_nis = student_nis_list[0]  # Above threshold, best
        good_match_nis = student_nis_list[1]  # Above threshold, but not best
        poor_match_nis = student_nis_list[2]  # Below threshold
        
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
        
        # Find indices
        best_indices = [i for i, nis in enumerate(all_nis_list) if nis == best_match_nis]
        good_indices = [i for i, nis in enumerate(all_nis_list) if nis == good_match_nis]
        poor_indices = [i for i, nis in enumerate(all_nis_list) if nis == poor_match_nis]
        
        assume(len(best_indices) > 0 and len(good_indices) > 0 and len(poor_indices) > 0)
        
        # Mock face_distance
        def mock_face_distance(known_encodings_list, test_enc):
            """Return varying distances"""
            distances = np.ones(len(known_encodings_list)) * 0.8  # Default poor
            
            # Poor match: below threshold (distance 0.15 = confidence 0.85)
            for idx in poor_indices:
                distances[idx] = 0.15
            
            # Good match: above threshold (distance 0.08 = confidence 0.92)
            for idx in good_indices:
                distances[idx] = 0.08
            
            # Best match: above threshold and best (distance 0.03 = confidence 0.97)
            for idx in best_indices:
                distances[idx] = 0.03
            
            return distances
        
        face_detector.face_distance.side_effect = mock_face_distance
        
        # Call recognize_face
        result = service.recognize_face(test_encoding)
        
        # Property verification: Should identify best match above threshold
        # Should NOT identify the poor match even though it exists
        assert result == best_match_nis, \
            f"Expected to identify best match {best_match_nis} (ignoring below-threshold match), but got {result}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
