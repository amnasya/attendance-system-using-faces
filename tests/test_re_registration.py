"""Property-based test for re-registration capability

Feature: face-attendance-system, Property 25: Re-registration capability
Validates: Requirements 8.3
"""
import pytest
import numpy as np
import sys
from unittest.mock import Mock, patch
from hypothesis import given, settings, strategies as st
from datetime import datetime

# Mock face_recognition before importing anything from src
sys.modules['face_recognition'] = Mock()

from src.services.registration_service import RegistrationService
from src.models.student import Student
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository


# Mock classes for testing

class MockCameraManager:
    """Mock camera manager for testing"""
    
    def __init__(self):
        self._initialized = False
        self.frame_count = 0
    
    def is_initialized(self):
        return self._initialized
    
    def initialize(self):
        self._initialized = True
        return True
    
    def capture_frame(self):
        self.frame_count += 1
        return np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    
    def preprocess_frame(self, frame, convert_to_rgb=True):
        if convert_to_rgb and len(frame.shape) == 3:
            return frame[:, :, ::-1].copy()
        return frame.copy()
    
    def release(self):
        self._initialized = False


class MockFaceDetector:
    """Mock face detector for testing"""
    
    def __init__(self):
        self.encoding_counter = 0
    
    def detect_faces(self, image):
        height, width = image.shape[:2]
        top = height // 4
        left = width // 4
        bottom = top + height // 3
        right = left + width // 3
        return [(top, right, bottom, left)]
    
    def generate_encoding(self, image, face_location):
        # Generate unique encodings each time
        self.encoding_counter += 1
        encoding = np.random.rand(128)
        # Add a unique marker to distinguish encodings
        encoding[0] = self.encoding_counter
        return encoding


class MockQualityChecker:
    """Mock quality checker for testing"""
    
    def check_quality(self, frame, face_location):
        return True, "Good quality"


class MockStudentRepository:
    """Mock student repository for testing"""
    
    def __init__(self):
        self.students = {}
    
    def create(self, student):
        if student.nis in self.students:
            raise ValueError(f"Student with NIS {student.nis} already exists")
        self.students[student.nis] = student
        return True
    
    def get_by_nis(self, nis):
        return self.students.get(nis)
    
    def exists(self, nis):
        return nis in self.students
    
    def update(self, student):
        if student.nis not in self.students:
            return False
        self.students[student.nis] = student
        return True
    
    def delete(self, nis):
        if nis in self.students:
            del self.students[nis]
            return True
        return False


class MockEncodingRepository:
    """Mock encoding repository for testing"""
    
    def __init__(self):
        self.encodings = {}
    
    def save(self, nis, encodings):
        self.encodings[nis] = encodings
        return True
    
    def get(self, nis):
        return self.encodings.get(nis)
    
    def delete(self, nis):
        if nis in self.encodings:
            del self.encodings[nis]
            return True
        return False


# Hypothesis strategies

@st.composite
def student_strategy(draw):
    """Generate random valid student data"""
    # Generate valid name (letters and spaces)
    name_parts = draw(st.lists(
        st.text(min_size=2, max_size=10, alphabet=st.characters(whitelist_categories=('L',))),
        min_size=1,
        max_size=3
    ))
    name = " ".join(name_parts)
    
    # Generate valid NIS (digits)
    nis = draw(st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    
    # Generate valid class name
    class_name = draw(st.sampled_from(['10A', '10B', '11A', '11B', '12A', '12B']))
    
    # Generate number of encodings
    num_encodings = draw(st.integers(min_value=5, max_value=15))
    
    return Student(
        nis=nis,
        name=name,
        class_name=class_name,
        num_encodings=num_encodings,
        registered_date=datetime.now()
    )


# Property-based tests

class TestReRegistrationCapability:
    """Property-based tests for re-registration capability"""
    
    @settings(max_examples=100)
    @given(student=student_strategy())
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_updates_encodings(self, mock_sleep, student):
        """
        Feature: face-attendance-system, Property 25: Re-registration capability
        Validates: Requirements 8.3
        
        For any existing student record, the Registration Module should allow 
        updating the student's facial encodings with new images.
        
        This test verifies that:
        1. Re-registration succeeds for existing students
        2. New encodings replace old encodings
        3. The number of encodings is updated correctly
        4. Student information remains intact
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Create initial student with original encodings
        original_encodings = [np.random.rand(128) for _ in range(student.num_encodings)]
        mock_student_repo.create(student)
        mock_encoding_repo.save(student.nis, original_encodings)
        
        # Store original encoding markers for comparison
        original_markers = [enc[0] for enc in original_encodings]
        
        # Act - Re-register the student with new images
        num_new_images = 10
        success, message = service.re_register_student(student.nis, num_images=num_new_images)
        
        # Assert
        # 1. Re-registration should succeed
        assert success is True, f"Re-registration failed: {message}"
        assert "successfully re-registered" in message.lower()
        
        # 2. Student should still exist in repository
        updated_student = mock_student_repo.get_by_nis(student.nis)
        assert updated_student is not None
        
        # 3. Student information should remain intact (name, class)
        assert updated_student.name == student.name
        assert updated_student.class_name == student.class_name
        assert updated_student.nis == student.nis
        
        # 4. New encodings should be saved
        new_encodings = mock_encoding_repo.get(student.nis)
        assert new_encodings is not None
        assert len(new_encodings) == num_new_images
        
        # 5. Encodings should be different from original (new encodings replace old)
        new_markers = [enc[0] for enc in new_encodings]
        # The markers should be different because MockFaceDetector increments counter
        assert new_markers != original_markers
        
        # 6. Student's num_encodings should be updated
        assert updated_student.num_encodings == num_new_images
    
    @settings(max_examples=100)
    @given(student=student_strategy())
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_preserves_student_identity(self, mock_sleep, student):
        """
        Feature: face-attendance-system, Property 25: Re-registration capability
        Validates: Requirements 8.3
        
        For any existing student, re-registration should preserve the student's
        identity (NIS, name, class) while updating only the facial encodings.
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Create initial student
        original_encodings = [np.random.rand(128) for _ in range(student.num_encodings)]
        mock_student_repo.create(student)
        mock_encoding_repo.save(student.nis, original_encodings)
        
        # Store original student data
        original_name = student.name
        original_class = student.class_name
        original_nis = student.nis
        
        # Act - Re-register
        success, message = service.re_register_student(student.nis, num_images=8)
        
        # Assert
        assert success is True
        
        # Verify student identity is preserved
        updated_student = mock_student_repo.get_by_nis(student.nis)
        assert updated_student.nis == original_nis
        assert updated_student.name == original_name
        assert updated_student.class_name == original_class
    
    @settings(max_examples=100)
    @given(nis=st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_fails_for_nonexistent_student(self, mock_sleep, nis):
        """
        Feature: face-attendance-system, Property 25: Re-registration capability
        Validates: Requirements 8.3
        
        For any NIS that doesn't correspond to an existing student,
        re-registration should fail with an appropriate error message.
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Act - Try to re-register non-existent student
        success, message = service.re_register_student(nis, num_images=5)
        
        # Assert
        assert success is False
        assert "not found" in message.lower()
    
    @settings(max_examples=100)
    @given(student=student_strategy(), num_images=st.integers(min_value=5, max_value=20))
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_with_different_image_counts(self, mock_sleep, student, num_images):
        """
        Feature: face-attendance-system, Property 25: Re-registration capability
        Validates: Requirements 8.3
        
        For any existing student and any valid number of images,
        re-registration should succeed and update the encoding count accordingly.
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Create initial student
        original_encodings = [np.random.rand(128) for _ in range(student.num_encodings)]
        mock_student_repo.create(student)
        mock_encoding_repo.save(student.nis, original_encodings)
        
        # Act - Re-register with different number of images
        success, message = service.re_register_student(student.nis, num_images=num_images)
        
        # Assert
        assert success is True
        
        # Verify encoding count matches requested number
        updated_student = mock_student_repo.get_by_nis(student.nis)
        assert updated_student.num_encodings == num_images
        
        new_encodings = mock_encoding_repo.get(student.nis)
        assert len(new_encodings) == num_images
    
    @settings(max_examples=100)
    @given(student=student_strategy())
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_multiple_times(self, mock_sleep, student):
        """
        Feature: face-attendance-system, Property 25: Re-registration capability
        Validates: Requirements 8.3
        
        For any existing student, multiple re-registrations should succeed,
        with each re-registration replacing the previous encodings.
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Create initial student
        original_encodings = [np.random.rand(128) for _ in range(student.num_encodings)]
        mock_student_repo.create(student)
        mock_encoding_repo.save(student.nis, original_encodings)
        
        # Act - Re-register multiple times
        success1, _ = service.re_register_student(student.nis, num_images=8)
        encodings_after_first = mock_encoding_repo.get(student.nis)
        first_markers = [enc[0] for enc in encodings_after_first]
        
        success2, _ = service.re_register_student(student.nis, num_images=12)
        encodings_after_second = mock_encoding_repo.get(student.nis)
        second_markers = [enc[0] for enc in encodings_after_second]
        
        # Assert
        assert success1 is True
        assert success2 is True
        
        # Each re-registration should produce different encodings
        assert first_markers != second_markers
        
        # Final encoding count should match last re-registration
        updated_student = mock_student_repo.get_by_nis(student.nis)
        assert updated_student.num_encodings == 12
        assert len(encodings_after_second) == 12
