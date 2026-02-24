"""Property-based tests for image capture completeness

Feature: face-attendance-system, Property 2: Image capture completeness
Validates: Requirements 1.2
"""
import pytest
import numpy as np
import sys
import time
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, MagicMock, patch

# Mock face_recognition before importing anything from src
sys.modules['face_recognition'] = Mock()

from src.services.registration_service import RegistrationService
from src.utils.camera import CameraManager
from src.utils.face_utils import FaceDetector, QualityChecker


# Custom Hypothesis strategies for generating test data

@st.composite
def num_images_strategy(draw):
    """Generate valid number of images to capture (1-20)"""
    return draw(st.integers(min_value=1, max_value=20))


@st.composite
def nis_strategy(draw):
    """Generate valid NIS for testing"""
    length = draw(st.integers(min_value=3, max_value=10))
    chars = draw(st.lists(
        st.sampled_from('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
        min_size=length,
        max_size=length
    ))
    return ''.join(chars)


class MockCameraManager:
    """Mock camera manager that simulates successful frame capture"""
    
    def __init__(self):
        self._initialized = False
        self.frame_count = 0
    
    def is_initialized(self):
        return self._initialized
    
    def initialize(self):
        self._initialized = True
        return True
    
    def capture_frame(self):
        """Return a mock frame (640x480 BGR image)"""
        self.frame_count += 1
        # Create a simple BGR frame with some variation
        frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        return frame
    
    def preprocess_frame(self, frame, convert_to_rgb=True):
        """Convert BGR to RGB if requested"""
        if convert_to_rgb and len(frame.shape) == 3:
            # Simple RGB conversion simulation
            return frame[:, :, ::-1].copy()
        return frame.copy()
    
    def release(self):
        self._initialized = False


class MockFaceDetector:
    """Mock face detector that always detects exactly one face"""
    
    def detect_faces(self, image):
        """Return a single face location"""
        # Return face location as (top, right, bottom, left)
        height, width = image.shape[:2]
        # Face in center of image, reasonable size
        face_height = height // 3
        face_width = width // 3
        top = height // 3
        left = width // 3
        bottom = top + face_height
        right = left + face_width
        return [(top, right, bottom, left)]
    
    def generate_encoding(self, image, face_location):
        """Return a mock encoding (128-dimensional vector)"""
        return np.random.rand(128)


class MockQualityChecker:
    """Mock quality checker that always returns good quality"""
    
    def check_quality(self, frame, face_location):
        """Always return good quality"""
        return True, "Good quality"


class TestImageCaptureCompleteness:
    """Test suite for Property 2: Image capture completeness
    
    Property: For any facial capture session, the Registration Module 
    should return at least 10 images (or the specified number).
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        nis=nis_strategy(),
        num_images=num_images_strategy()
    )
    @patch('src.services.registration_service.time.sleep')  # Mock sleep to make tests run faster
    def test_capture_images_returns_requested_number(self, mock_sleep, nis, num_images):
        """
        Feature: face-attendance-system, Property 2: Image capture completeness
        Validates: Requirements 1.2
        
        Test that capture_images returns at least the requested number of images.
        
        For any valid capture session with specified number of images:
        1. Call capture_images with num_images parameter
        2. Verify that at least num_images are returned
        3. Verify that all returned items are valid numpy arrays (images)
        """
        # Arrange - Create registration service with mocked dependencies
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        
        service = RegistrationService(
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Act - Capture images
        captured_images, error_msg = service.capture_images(nis, num_images)
        
        # Assert - Should return at least num_images
        assert len(captured_images) >= num_images, \
            f"Expected at least {num_images} images, got {len(captured_images)}. Error: {error_msg}"
        
        # Assert - All captured items should be numpy arrays
        for i, img in enumerate(captured_images):
            assert isinstance(img, np.ndarray), \
                f"Image {i} is not a numpy array, got {type(img)}"
            assert len(img.shape) == 3, \
                f"Image {i} should be 3D array (height, width, channels), got shape {img.shape}"
        
        # Assert - No error message should be present
        assert error_msg == "", \
            f"Expected no error message, got: {error_msg}"
    
    @settings(max_examples=50, deadline=None)
    @given(nis=nis_strategy())
    @patch('src.services.registration_service.time.sleep')  # Mock sleep to make tests run faster
    def test_capture_images_default_minimum_ten(self, mock_sleep, nis):
        """
        Feature: face-attendance-system, Property 2: Image capture completeness
        Validates: Requirements 1.2
        
        Test that capture_images returns at least 10 images by default.
        
        For any capture session without specifying num_images:
        1. Call capture_images without num_images parameter
        2. Verify that at least 10 images are returned (default minimum)
        3. Verify no error occurred
        """
        # Arrange - Create registration service with mocked dependencies
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        
        service = RegistrationService(
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Act - Capture images without specifying num_images (should use default)
        captured_images, error_msg = service.capture_images(nis)
        
        # Assert - Should return at least 10 images (default minimum from requirements)
        assert len(captured_images) >= 10, \
            f"Expected at least 10 images by default, got {len(captured_images)}. Error: {error_msg}"
        
        # Assert - All captured items should be valid images
        for img in captured_images:
            assert isinstance(img, np.ndarray), \
                f"Captured item is not a numpy array"
            assert len(img.shape) == 3, \
                f"Image should be 3D array"
        
        # Assert - No error message
        assert error_msg == "", \
            f"Expected no error message, got: {error_msg}"
    
    @settings(max_examples=50, deadline=None)
    @given(
        nis=nis_strategy(),
        num_images=st.integers(min_value=1, max_value=5)
    )
    @patch('src.services.registration_service.time.sleep')  # Mock sleep to make tests run faster
    def test_capture_images_completeness_with_small_numbers(self, mock_sleep, nis, num_images):
        """
        Feature: face-attendance-system, Property 2: Image capture completeness
        Validates: Requirements 1.2
        
        Test that capture_images works correctly even with small numbers.
        
        For any capture session with small number of images (1-5):
        1. Call capture_images with small num_images
        2. Verify that exactly the requested number is returned
        3. Verify all images are valid
        """
        # Arrange
        mock_camera = MockCameraManager()
        mock_detector = MockFaceDetector()
        mock_quality = MockQualityChecker()
        
        service = RegistrationService(
            camera_manager=mock_camera,
            face_detector=mock_detector,
            quality_checker=mock_quality
        )
        
        # Act
        captured_images, error_msg = service.capture_images(nis, num_images)
        
        # Assert - Should return at least the requested number
        assert len(captured_images) >= num_images, \
            f"Expected at least {num_images} images, got {len(captured_images)}"
        
        # Assert - All images should be valid numpy arrays
        for img in captured_images:
            assert isinstance(img, np.ndarray)
            assert len(img.shape) == 3
