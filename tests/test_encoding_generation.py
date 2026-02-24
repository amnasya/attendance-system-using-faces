"""Property-based tests for encoding generation

Feature: face-attendance-system, Property 3: Encoding generation
Validates: Requirements 1.3
"""
import pytest
import numpy as np
import sys
from hypothesis import given, strategies as st, settings, assume
from unittest.mock import Mock, patch

# Mock face_recognition before importing anything from src
sys.modules['face_recognition'] = Mock()

from src.services.registration_service import RegistrationService
from src.utils.face_utils import FaceDetector


# Custom Hypothesis strategies for generating test data

@st.composite
def valid_image_strategy(draw):
    """Generate valid facial images (RGB numpy arrays)"""
    # Generate realistic image dimensions
    height = draw(st.integers(min_value=200, max_value=1080))
    width = draw(st.integers(min_value=200, max_value=1920))
    
    # Create RGB image (3 channels)
    image = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    return image


@st.composite
def image_list_strategy(draw):
    """Generate a list of valid facial images"""
    num_images = draw(st.integers(min_value=1, max_value=20))
    images = []
    for _ in range(num_images):
        image = draw(valid_image_strategy())
        images.append(image)
    return images


class MockFaceDetector:
    """Mock face detector that successfully generates encodings"""
    
    def detect_faces(self, image):
        """Return a single face location for any image"""
        height, width = image.shape[:2]
        # Face in center of image
        face_height = height // 3
        face_width = width // 3
        top = height // 3
        left = width // 3
        bottom = top + face_height
        right = left + face_width
        return [(top, right, bottom, left)]
    
    def generate_encoding(self, image, face_location):
        """Return a valid mock encoding (128-dimensional vector)"""
        # Simulate successful encoding generation
        return np.random.rand(128)


class MockFaceDetectorNoFace:
    """Mock face detector that fails to detect faces"""
    
    def detect_faces(self, image):
        """Return no face locations"""
        return []
    
    def generate_encoding(self, image, face_location):
        """Should not be called if no face detected"""
        return None


class MockFaceDetectorEncodingFailure:
    """Mock face detector that detects faces but fails to generate encodings"""
    
    def detect_faces(self, image):
        """Return a single face location"""
        height, width = image.shape[:2]
        face_height = height // 3
        face_width = width // 3
        top = height // 3
        left = width // 3
        bottom = top + face_height
        right = left + face_width
        return [(top, right, bottom, left)]
    
    def generate_encoding(self, image, face_location):
        """Return None to simulate encoding failure"""
        return None


class TestEncodingGeneration:
    """Test suite for Property 3: Encoding generation
    
    Property: For any set of valid facial images, the Registration Module 
    should successfully generate face encodings without errors.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(images=image_list_strategy())
    def test_generate_encodings_succeeds_with_valid_images(self, images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings successfully creates encodings from valid images.
        
        For any set of valid facial images:
        1. Call generate_encodings with the images
        2. Verify that encodings are generated without errors
        3. Verify that at least some encodings are returned
        4. Verify that all encodings are valid numpy arrays with correct shape
        """
        # Arrange - Create registration service with mock detector
        mock_detector = MockFaceDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act - Generate encodings from images
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert - Should generate encodings successfully
        assert len(encodings) > 0, \
            f"Expected at least one encoding from {len(images)} images, got {len(encodings)}. Error: {error_msg}"
        
        # Assert - No error message should be present
        assert error_msg == "", \
            f"Expected no error message, got: {error_msg}"
        
        # Assert - All encodings should be valid numpy arrays
        for i, encoding in enumerate(encodings):
            assert isinstance(encoding, np.ndarray), \
                f"Encoding {i} is not a numpy array, got {type(encoding)}"
            assert encoding.shape == (128,), \
                f"Encoding {i} should be 128-dimensional, got shape {encoding.shape}"
            assert encoding.dtype in [np.float32, np.float64], \
                f"Encoding {i} should be float type, got {encoding.dtype}"
    
    @settings(max_examples=100, deadline=None)
    @given(images=image_list_strategy())
    def test_generate_encodings_returns_correct_count(self, images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings returns encodings for all valid images.
        
        For any set of valid facial images:
        1. Call generate_encodings with the images
        2. Verify that the number of encodings matches the number of images
           (assuming all images contain detectable faces)
        """
        # Arrange
        mock_detector = MockFaceDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert - Should generate one encoding per image (all have faces in mock)
        assert len(encodings) == len(images), \
            f"Expected {len(images)} encodings, got {len(encodings)}. Error: {error_msg}"
        
        # Assert - No error
        assert error_msg == ""
    
    @settings(max_examples=50, deadline=None)
    @given(images=image_list_strategy())
    def test_generate_encodings_handles_no_face_gracefully(self, images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings handles images with no detectable faces gracefully.
        
        For any set of images where no faces are detected:
        1. Call generate_encodings with the images
        2. Verify that an appropriate error is returned
        3. Verify that the function doesn't crash
        """
        # Arrange - Use detector that finds no faces
        mock_detector = MockFaceDetectorNoFace()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert - Should return empty list and error message
        assert len(encodings) == 0, \
            f"Expected no encodings when no faces detected, got {len(encodings)}"
        
        assert error_msg != "", \
            "Expected error message when no faces detected"
        
        assert "failed" in error_msg.lower() or "no" in error_msg.lower(), \
            f"Error message should indicate failure, got: {error_msg}"
    
    @settings(max_examples=50, deadline=None)
    @given(num_images=st.integers(min_value=1, max_value=15))
    def test_generate_encodings_with_varying_image_counts(self, num_images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings works correctly with varying numbers of images.
        
        For any number of valid images:
        1. Generate that many images
        2. Call generate_encodings
        3. Verify correct number of encodings are returned
        """
        # Arrange
        mock_detector = MockFaceDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        # Generate images
        images = [np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8) 
                  for _ in range(num_images)]
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert
        assert len(encodings) == num_images, \
            f"Expected {num_images} encodings, got {len(encodings)}"
        assert error_msg == ""
    
    def test_generate_encodings_rejects_empty_list(self):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings handles empty image list appropriately.
        
        Edge case: Empty image list
        1. Call generate_encodings with empty list
        2. Verify appropriate error is returned
        """
        # Arrange
        mock_detector = MockFaceDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act
        encodings, error_msg = service.generate_encodings([])
        
        # Assert
        assert len(encodings) == 0, \
            "Expected no encodings from empty image list"
        assert error_msg != "", \
            "Expected error message for empty image list"
        assert "no images" in error_msg.lower(), \
            f"Error message should mention 'no images', got: {error_msg}"
    
    @settings(max_examples=50, deadline=None)
    @given(images=image_list_strategy())
    def test_generate_encodings_handles_encoding_failure(self, images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings handles encoding generation failures gracefully.
        
        For any set of images where encoding generation fails:
        1. Call generate_encodings with images
        2. Verify that the function handles the failure gracefully
        3. Verify appropriate error message is returned
        """
        # Arrange - Use detector that fails to generate encodings
        mock_detector = MockFaceDetectorEncodingFailure()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act
        encodings, error_msg = service.generate_encodings(images)
        
        # Assert - Should return empty list and error
        assert len(encodings) == 0, \
            f"Expected no encodings when generation fails, got {len(encodings)}"
        
        assert error_msg != "", \
            "Expected error message when encoding generation fails"
    
    @settings(max_examples=50, deadline=None)
    @given(images=image_list_strategy())
    def test_generate_encodings_produces_consistent_output_format(self, images):
        """
        Feature: face-attendance-system, Property 3: Encoding generation
        Validates: Requirements 1.3
        
        Test that generate_encodings always produces consistent output format.
        
        For any set of valid images:
        1. Call generate_encodings
        2. Verify output is always a tuple of (list, string)
        3. Verify list contains numpy arrays
        4. Verify string is the error message
        """
        # Arrange
        mock_detector = MockFaceDetector()
        service = RegistrationService(face_detector=mock_detector)
        
        # Act
        result = service.generate_encodings(images)
        
        # Assert - Output format
        assert isinstance(result, tuple), \
            f"Expected tuple output, got {type(result)}"
        assert len(result) == 2, \
            f"Expected 2-element tuple, got {len(result)} elements"
        
        encodings, error_msg = result
        
        assert isinstance(encodings, list), \
            f"Expected list of encodings, got {type(encodings)}"
        assert isinstance(error_msg, str), \
            f"Expected string error message, got {type(error_msg)}"
        
        # All items in encodings list should be numpy arrays
        for encoding in encodings:
            assert isinstance(encoding, np.ndarray), \
                f"Expected numpy array, got {type(encoding)}"
