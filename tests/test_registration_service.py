"""Unit tests for registration service

Tests registration with valid student data, rejection of invalid inputs,
and encoding generation with various image sets.
"""
import pytest
import numpy as np
import sys
import tempfile
import os
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

# Mock face_recognition before importing anything from src
sys.modules['face_recognition'] = Mock()

from src.services.registration_service import RegistrationService
from src.models.student import Student
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.camera import CameraManager
from src.utils.face_utils import FaceDetector, QualityChecker


# Mock classes for testing

class MockCameraManager:
    """Mock camera manager for testing"""
    
    def __init__(self, should_fail=False):
        self._initialized = False
        self.should_fail = should_fail
        self.frame_count = 0
    
    def is_initialized(self):
        return self._initialized
    
    def initialize(self):
        if self.should_fail:
            return False
        self._initialized = True
        return True
    
    def capture_frame(self):
        if self.should_fail:
            return None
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
    
    def __init__(self, num_faces=1, should_fail_encoding=False):
        self.num_faces = num_faces
        self.should_fail_encoding = should_fail_encoding
    
    def detect_faces(self, image):
        if self.num_faces == 0:
            return []
        
        height, width = image.shape[:2]
        faces = []
        for i in range(self.num_faces):
            top = height // 4 + i * 50
            left = width // 4 + i * 50
            bottom = top + height // 3
            right = left + width // 3
            faces.append((top, right, bottom, left))
        return faces
    
    def generate_encoding(self, image, face_location):
        if self.should_fail_encoding:
            return None
        return np.random.rand(128)


class MockQualityChecker:
    """Mock quality checker for testing"""
    
    def __init__(self, is_good_quality=True):
        self.is_good_quality = is_good_quality
    
    def check_quality(self, frame, face_location):
        if self.is_good_quality:
            return True, "Good quality"
        return False, "Poor quality"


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
    
    def delete(self, nis):
        if nis in self.students:
            del self.students[nis]
            return True
        return False


class MockEncodingRepository:
    """Mock encoding repository for testing"""
    
    def __init__(self, should_fail=False):
        self.encodings = {}
        self.should_fail = should_fail
    
    def save(self, nis, encodings):
        if self.should_fail:
            return False
        self.encodings[nis] = encodings
        return True
    
    def get(self, nis):
        return self.encodings.get(nis)
    
    def delete(self, nis):
        if nis in self.encodings:
            del self.encodings[nis]
            return True
        return False


# Test class

class TestRegistrationService:
    """Unit tests for RegistrationService"""
    
    # Tests for registration with valid student data
    
    def test_validate_student_data_accepts_valid_input(self):
        """Test that validate_student_data accepts valid student data"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="John Doe",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is True
        assert error_msg == ""
    
    def test_save_student_data_succeeds_with_valid_data(self):
        """Test that save_student_data successfully saves valid student data"""
        # Arrange
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo
        )
        
        student = Student(
            nis="12345",
            name="John Doe",
            class_name="10A",
            num_encodings=0
        )
        encodings = [np.random.rand(128) for _ in range(10)]
        
        # Act
        success, error_msg = service.save_student_data(student, encodings)
        
        # Assert
        assert success is True
        assert error_msg == ""
        assert mock_student_repo.exists("12345")
        assert "12345" in mock_encoding_repo.encodings
        assert len(mock_encoding_repo.encodings["12345"]) == 10
    
    @patch('src.services.registration_service.time.sleep')
    def test_register_student_complete_workflow_succeeds(self, mock_sleep):
        """Test complete registration workflow with valid data"""
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector(num_faces=1)
        mock_quality = MockQualityChecker(is_good_quality=True)
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository()
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo,
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Act
        success, message = service.register_student(
            name="John Doe",
            nis="12345",
            class_name="10A",
            num_images=5  # Use smaller number for faster test
        )
        
        # Assert
        assert success is True
        assert "Successfully registered" in message
        assert mock_student_repo.exists("12345")
        assert "12345" in mock_encoding_repo.encodings
    
    # Tests for rejection of invalid inputs
    
    def test_validate_student_data_rejects_empty_name(self):
        """Test that validate_student_data rejects empty name"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "name" in error_msg.lower()
    
    def test_validate_student_data_rejects_whitespace_name(self):
        """Test that validate_student_data rejects whitespace-only name"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="   ",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "name" in error_msg.lower()
    
    def test_validate_student_data_rejects_short_name(self):
        """Test that validate_student_data rejects name shorter than 2 characters"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="A",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "name" in error_msg.lower()
        assert "2 characters" in error_msg.lower()
    
    def test_validate_student_data_rejects_empty_nis(self):
        """Test that validate_student_data rejects empty NIS"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="John Doe",
            nis="",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "nis" in error_msg.lower()
    
    def test_validate_student_data_rejects_short_nis(self):
        """Test that validate_student_data rejects NIS shorter than 3 characters"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="John Doe",
            nis="12",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "nis" in error_msg.lower()
        assert "3 characters" in error_msg.lower()
    
    def test_validate_student_data_rejects_empty_class_name(self):
        """Test that validate_student_data rejects empty class name"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="John Doe",
            nis="12345",
            class_name=""
        )
        
        # Assert
        assert is_valid is False
        assert "class" in error_msg.lower()
    
    def test_validate_student_data_rejects_duplicate_nis(self):
        """Test that validate_student_data rejects duplicate NIS"""
        # Arrange
        mock_student_repo = MockStudentRepository()
        # Add existing student
        existing_student = Student(
            nis="12345",
            name="Jane Doe",
            class_name="10B",
            num_encodings=10
        )
        mock_student_repo.students["12345"] = existing_student
        
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        is_valid, error_msg = service.validate_student_data(
            name="John Doe",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert is_valid is False
        assert "already exists" in error_msg.lower()
    
    def test_save_student_data_rejects_empty_encodings(self):
        """Test that save_student_data rejects empty encodings list"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        student = Student(
            nis="12345",
            name="John Doe",
            class_name="10A",
            num_encodings=0
        )
        
        # Act
        success, error_msg = service.save_student_data(student, [])
        
        # Assert
        assert success is False
        assert "no encodings" in error_msg.lower()
    
    @patch('src.services.registration_service.time.sleep')
    def test_register_student_fails_with_invalid_name(self, mock_sleep):
        """Test that register_student fails with invalid name"""
        # Arrange
        service = RegistrationService(
            student_repo=MockStudentRepository(),
            encoding_repo=MockEncodingRepository()
        )
        
        # Act
        success, message = service.register_student(
            name="",
            nis="12345",
            class_name="10A"
        )
        
        # Assert
        assert success is False
        assert "name" in message.lower()
    
    # Tests for encoding generation with various image sets
    
    def test_generate_encodings_with_single_image(self):
        """Test encoding generation with a single image"""
        # Arrange
        mock_detector = MockFaceDetector(num_faces=1)
        service = RegistrationService(face_detector=mock_detector)
        
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        assert len(encodings) == 1
        assert error_msg == ""
        assert isinstance(encodings[0], np.ndarray)
        assert encodings[0].shape == (128,)
    
    def test_generate_encodings_with_multiple_images(self):
        """Test encoding generation with multiple images"""
        # Arrange
        mock_detector = MockFaceDetector(num_faces=1)
        service = RegistrationService(face_detector=mock_detector)
        
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8) for _ in range(10)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        assert len(encodings) == 10
        assert error_msg == ""
        for encoding in encodings:
            assert isinstance(encoding, np.ndarray)
            assert encoding.shape == (128,)
    
    def test_generate_encodings_with_no_face_detected(self):
        """Test encoding generation when no face is detected"""
        # Arrange
        mock_detector = MockFaceDetector(num_faces=0)
        service = RegistrationService(face_detector=mock_detector)
        
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8) for _ in range(5)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        assert len(encodings) == 0
        assert error_msg != ""
        assert "failed" in error_msg.lower()
    
    def test_generate_encodings_with_encoding_failure(self):
        """Test encoding generation when encoding generation fails"""
        # Arrange
        mock_detector = MockFaceDetector(num_faces=1, should_fail_encoding=True)
        service = RegistrationService(face_detector=mock_detector)
        
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8) for _ in range(5)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        assert len(encodings) == 0
        assert error_msg != ""
    
    def test_generate_encodings_with_mixed_results(self):
        """Test encoding generation with some images having faces and some not"""
        # Arrange
        # Create a detector that alternates between detecting and not detecting faces
        class AlternatingDetector:
            def __init__(self):
                self.call_count = 0
            
            def detect_faces(self, image):
                self.call_count += 1
                if self.call_count % 2 == 0:
                    return []  # No face
                height, width = image.shape[:2]
                return [(height//4, width//2, height//2, width//4)]
            
            def generate_encoding(self, image, face_location):
                return np.random.rand(128)
        
        mock_detector = AlternatingDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8) for _ in range(10)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        # Should get encodings for about half the images (those where face was detected)
        assert len(encodings) > 0
        assert len(encodings) < len(images)
    
    def test_generate_encodings_with_empty_list(self):
        """Test encoding generation with empty image list"""
        # Arrange
        service = RegistrationService()
        
        # Act
        encodings, error_msg = service.generate_encodings([])
        
        # Assert
        assert len(encodings) == 0
        assert error_msg != ""
        assert "no images" in error_msg.lower()
    
    @patch('src.services.registration_service.time.sleep')
    def test_capture_images_with_camera_failure(self, mock_sleep):
        """Test capture_images when camera fails to initialize"""
        # Arrange
        mock_camera = MockCameraManager(should_fail=True)
        service = RegistrationService(camera_manager=mock_camera)
        
        # Act
        images, error_msg = service.capture_images("12345", num_images=5)
        
        # Assert
        assert len(images) == 0
        assert error_msg != ""
        assert "camera" in error_msg.lower()
    
    def test_save_student_data_rollback_on_encoding_save_failure(self):
        """Test that save_student_data rolls back student creation if encoding save fails"""
        # Arrange
        mock_student_repo = MockStudentRepository()
        mock_encoding_repo = MockEncodingRepository(should_fail=True)
        service = RegistrationService(
            student_repo=mock_student_repo,
            encoding_repo=mock_encoding_repo
        )
        
        student = Student(
            nis="12345",
            name="John Doe",
            class_name="10A",
            num_encodings=0
        )
        encodings = [np.random.rand(128) for _ in range(10)]
        
        # Act
        success, error_msg = service.save_student_data(student, encodings)
        
        # Assert
        assert success is False
        assert error_msg != ""
        # Student should be rolled back (not in repository)
        assert not mock_student_repo.exists("12345")
    
    def test_cleanup_releases_camera(self):
        """Test that cleanup releases camera resources"""
        # Arrange
        mock_camera = MockCameraManager()
        mock_camera.initialize()
        service = RegistrationService(camera_manager=mock_camera)
        
        assert mock_camera.is_initialized() is True
        
        # Act
        service.cleanup()
        
        # Assert
        assert mock_camera.is_initialized() is False
