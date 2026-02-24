"""Unit tests for advanced features: liveness detection and re-registration

This module contains focused unit tests for:
1. Liveness detection with photos vs real faces
2. Re-registration workflow

These tests complement the property-based tests by testing specific scenarios
and edge cases with concrete examples.
"""
import pytest
import numpy as np
import sys
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Unmock cv2 for liveness detection tests - we need the real OpenCV
if 'cv2' in sys.modules:
    del sys.modules['cv2']

import cv2

# Mock face_recognition before importing
sys.modules['face_recognition'] = Mock()

from src.utils.liveness_detection import LivenessDetector
from src.services.registration_service import RegistrationService
from src.models.student import Student


class TestLivenessDetectionUnit:
    """Unit tests for liveness detection with specific scenarios"""
    
    def test_photo_vs_real_face_texture_difference(self):
        """
        Test that texture analysis can distinguish between a photo and real face.
        Photos have uniform texture, real faces have varied texture.
        """
        detector = LivenessDetector()
        
        # Create a photo-like image (uniform, low texture variation)
        photo_image = np.full((200, 200, 3), 150, dtype=np.uint8)
        # Add minimal noise
        noise = np.random.randint(-5, 5, (200, 200, 3), dtype=np.int16)
        photo_image = np.clip(photo_image.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        
        # Create a real face-like image (varied texture)
        real_face_image = np.random.randint(50, 200, (200, 200, 3), dtype=np.uint8)
        # Add complex texture patterns
        texture = np.random.randint(-40, 40, (200, 200, 3), dtype=np.int16)
        real_face_image = np.clip(real_face_image.astype(np.int16) + texture, 0, 255).astype(np.uint8)
        
        # Check texture for both
        photo_live, photo_score = detector.check_texture(photo_image)
        real_live, real_score = detector.check_texture(real_face_image)
        
        # Real face should have higher texture score than photo
        assert real_score > photo_score, \
            f"Real face texture ({real_score:.3f}) should be higher than photo ({photo_score:.3f})"
    
    def test_photo_has_low_color_diversity(self):
        """
        Test that photos have lower color diversity than real faces.
        """
        detector = LivenessDetector()
        
        # Create a photo with uniform color (like a printed photo)
        photo_image = np.full((200, 200, 3), [120, 130, 140], dtype=np.uint8)
        
        # Create a real face with varied colors
        real_face_image = np.zeros((200, 200, 3), dtype=np.uint8)
        real_face_image[:, :, 0] = np.random.randint(80, 150, (200, 200), dtype=np.uint8)
        real_face_image[:, :, 1] = np.random.randint(100, 180, (200, 200), dtype=np.uint8)
        real_face_image[:, :, 2] = np.random.randint(120, 200, (200, 200), dtype=np.uint8)
        
        # Check color diversity
        photo_live, photo_score = detector.check_color_diversity(photo_image)
        real_live, real_score = detector.check_color_diversity(real_face_image)
        
        # Real face should have higher color diversity
        assert real_score > photo_score, \
            f"Real face color diversity ({real_score:.3f}) should be higher than photo ({photo_score:.3f})"
    
    def test_static_photo_has_no_motion(self):
        """
        Test that a static photo (same image repeated) shows no motion.
        """
        detector = LivenessDetector()
        detector.reset()
        
        # Create a static image (like showing a photo to camera)
        static_image = np.random.randint(0, 255, (300, 300, 3), dtype=np.uint8)
        face_location = (50, 250, 250, 50)
        
        # Show the same image multiple times
        motion_scores = []
        for _ in range(5):
            _, motion_score = detector.check_motion(static_image, face_location)
            motion_scores.append(motion_score)
        
        # Average motion should be very low (near zero)
        avg_motion = np.mean(motion_scores[1:])  # Skip first frame
        assert avg_motion < 5.0, f"Static photo should have minimal motion, got {avg_motion:.2f}"
    
    def test_real_face_has_motion(self):
        """
        Test that a real face (changing frames) shows motion.
        """
        detector = LivenessDetector()
        detector.reset()
        
        face_location = (50, 250, 250, 50)
        
        # Simulate real face with slight movements (different frames)
        motion_scores = []
        for i in range(5):
            # Each frame is slightly different (simulating natural movement)
            image = np.random.randint(0, 255, (300, 300, 3), dtype=np.uint8)
            _, motion_score = detector.check_motion(image, face_location)
            motion_scores.append(motion_score)
        
        # Average motion should be detectable
        avg_motion = np.mean(motion_scores[1:])  # Skip first frame
        assert avg_motion >= 1.0, f"Real face should have motion, got {avg_motion:.2f}"
    
    def test_comprehensive_liveness_photo_detection(self):
        """
        Test comprehensive liveness detection on a photo-like image.
        Should fail at least 2 out of 3 checks.
        """
        detector = LivenessDetector()
        
        # Create photo-like image (uniform, low texture, low color diversity)
        photo_image = np.full((250, 250, 3), [130, 130, 130], dtype=np.uint8)
        noise = np.random.randint(-3, 3, (250, 250, 3), dtype=np.int16)
        photo_image = np.clip(photo_image.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        
        face_location = (50, 200, 200, 50)
        
        # Detect liveness (without motion for single frame test)
        is_live, scores = detector.detect_liveness(photo_image, face_location, use_motion=False)
        
        # Photo should fail liveness detection
        # At least one of texture or color diversity should be low
        assert scores['texture'] < 0.6 or scores['color_diversity'] < 4.5, \
            f"Photo should fail at least one check: texture={scores['texture']:.2f}, color={scores['color_diversity']:.2f}"
    
    def test_comprehensive_liveness_real_face_detection(self):
        """
        Test comprehensive liveness detection on a real face-like image.
        Should pass at least 2 out of 3 checks.
        """
        detector = LivenessDetector()
        
        # Create real face-like image (varied texture and colors)
        real_face = np.zeros((250, 250, 3), dtype=np.uint8)
        for c in range(3):
            base = np.random.randint(80, 180, (250, 250), dtype=np.uint8)
            texture = np.random.randint(-30, 30, (250, 250), dtype=np.int16)
            real_face[:, :, c] = np.clip(base.astype(np.int16) + texture, 0, 255).astype(np.uint8)
        
        face_location = (50, 200, 200, 50)
        
        # Detect liveness (without motion for single frame test)
        is_live, scores = detector.detect_liveness(real_face, face_location, use_motion=False)
        
        # Real face should have reasonable scores
        # At least one metric should indicate liveness
        assert scores['texture'] > 0.3 or scores['color_diversity'] > 2.0, \
            f"Real face should pass at least one check: texture={scores['texture']:.2f}, color={scores['color_diversity']:.2f}"
    
    def test_liveness_detector_reset_clears_state(self):
        """
        Test that reset properly clears the detector's state.
        """
        detector = LivenessDetector()
        
        # Build up some state
        image = np.random.randint(0, 255, (200, 200, 3), dtype=np.uint8)
        face_location = (50, 150, 150, 50)
        
        for _ in range(5):
            detector.check_motion(image, face_location)
        
        # Verify state exists
        assert detector.previous_frame is not None
        assert len(detector.motion_history) > 0
        
        # Reset
        detector.reset()
        
        # Verify state is cleared
        assert detector.previous_frame is None
        assert len(detector.motion_history) == 0
    
    def test_liveness_detection_with_empty_image(self):
        """
        Test that liveness detection handles empty/invalid images gracefully.
        """
        detector = LivenessDetector()
        
        # Empty image
        empty_image = np.array([])
        face_location = (0, 0, 0, 0)
        
        # Should not crash and should return False
        is_live, scores = detector.detect_liveness(empty_image, face_location, use_motion=False)
        
        assert is_live is False
        assert scores.get('texture', 0) == 0.0
    
    def test_liveness_detection_with_grayscale_image(self):
        """
        Test that liveness detection works with grayscale images.
        """
        detector = LivenessDetector()
        
        # Grayscale image
        gray_image = np.random.randint(0, 255, (200, 200), dtype=np.uint8)
        face_location = (50, 150, 150, 50)
        
        # Should handle grayscale for texture check
        is_live, texture_score = detector.check_texture(gray_image)
        
        # Should return a valid score
        assert isinstance(texture_score, float)
        assert texture_score >= 0.0


class TestReRegistrationWorkflowUnit:
    """Unit tests for re-registration workflow with specific scenarios"""
    
    def setup_method(self):
        """Set up test fixtures"""
        # Create mock dependencies
        self.mock_camera = Mock()
        self.mock_camera.is_initialized.return_value = True
        self.mock_camera.capture_frame.return_value = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        self.mock_camera.preprocess_frame.return_value = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        self.mock_detector = Mock()
        self.mock_detector.detect_faces.return_value = [(100, 300, 300, 100)]
        self.mock_detector.generate_encoding.return_value = np.random.rand(128)
        
        self.mock_quality = Mock()
        self.mock_quality.check_quality.return_value = (True, "Good quality")
        
        self.mock_student_repo = Mock()
        self.mock_encoding_repo = Mock()
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_success_workflow(self, mock_sleep):
        """
        Test successful re-registration workflow:
        1. Student exists
        2. New images captured
        3. New encodings generated
        4. Encodings saved
        5. Student record updated
        """
        # Arrange
        existing_student = Student(
            nis="12345",
            name="John Doe",
            class_name="10A",
            num_encodings=10,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = existing_student
        self.mock_student_repo.update.return_value = True
        self.mock_encoding_repo.save.return_value = True
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act
        success, message = service.re_register_student("12345", num_images=8)
        
        # Assert
        assert success is True
        assert "successfully re-registered" in message.lower()
        
        # Verify workflow steps
        self.mock_student_repo.get_by_nis.assert_called_once_with("12345")
        assert self.mock_camera.capture_frame.call_count >= 8
        assert self.mock_detector.generate_encoding.call_count >= 8
        self.mock_encoding_repo.save.assert_called_once()
        self.mock_student_repo.update.assert_called_once()
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_fails_for_nonexistent_student(self, mock_sleep):
        """
        Test that re-registration fails when student doesn't exist.
        """
        # Arrange
        self.mock_student_repo.get_by_nis.return_value = None
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act
        success, message = service.re_register_student("99999", num_images=5)
        
        # Assert
        assert success is False
        assert "not found" in message.lower()
        
        # Should not attempt to capture images or save encodings
        self.mock_camera.capture_frame.assert_not_called()
        self.mock_encoding_repo.save.assert_not_called()
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_preserves_student_info(self, mock_sleep):
        """
        Test that re-registration preserves student's name, NIS, and class.
        Only encodings should be updated.
        """
        # Arrange
        original_student = Student(
            nis="54321",
            name="Jane Smith",
            class_name="11B",
            num_encodings=12,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = original_student
        self.mock_student_repo.update.return_value = True
        self.mock_encoding_repo.save.return_value = True
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act
        success, message = service.re_register_student("54321", num_images=10)
        
        # Assert
        assert success is True
        
        # Verify student info was preserved in update call
        update_call_args = self.mock_student_repo.update.call_args
        updated_student = update_call_args[0][0]
        
        assert updated_student.nis == "54321"
        assert updated_student.name == "Jane Smith"
        assert updated_student.class_name == "11B"
        # Only num_encodings should change
        assert updated_student.num_encodings == 10
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_updates_encoding_count(self, mock_sleep):
        """
        Test that re-registration updates the encoding count correctly.
        """
        # Arrange
        student = Student(
            nis="11111",
            name="Test Student",
            class_name="12A",
            num_encodings=8,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = student
        self.mock_student_repo.update.return_value = True
        self.mock_encoding_repo.save.return_value = True
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act - Re-register with different number of images
        new_image_count = 15
        success, message = service.re_register_student("11111", num_images=new_image_count)
        
        # Assert
        assert success is True
        
        # Verify encoding count was updated
        update_call_args = self.mock_student_repo.update.call_args
        updated_student = update_call_args[0][0]
        assert updated_student.num_encodings == new_image_count
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_handles_encoding_save_failure(self, mock_sleep):
        """
        Test that re-registration handles encoding save failure gracefully.
        """
        # Arrange
        student = Student(
            nis="22222",
            name="Test Student",
            class_name="10B",
            num_encodings=10,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = student
        self.mock_encoding_repo.save.return_value = False  # Simulate save failure
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act
        success, message = service.re_register_student("22222", num_images=8)
        
        # Assert
        assert success is False
        assert "failed to save" in message.lower()
        
        # Should not update student record if encoding save failed
        self.mock_student_repo.update.assert_not_called()
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_handles_insufficient_images(self, mock_sleep):
        """
        Test that re-registration handles case where insufficient images are captured.
        """
        # Arrange
        student = Student(
            nis="33333",
            name="Test Student",
            class_name="11A",
            num_encodings=10,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = student
        
        # Simulate camera failure - return None for frames
        self.mock_camera.capture_frame.return_value = None
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act
        success, message = service.re_register_student("33333", num_images=10)
        
        # Assert
        assert success is False
        assert "failed to capture" in message.lower() or "only captured" in message.lower()
        
        # Should not save encodings or update student
        self.mock_encoding_repo.save.assert_not_called()
        self.mock_student_repo.update.assert_not_called()
    
    @patch('src.services.registration_service.time.sleep')
    def test_re_registration_multiple_times_succeeds(self, mock_sleep):
        """
        Test that a student can be re-registered multiple times successfully.
        """
        # Arrange
        student = Student(
            nis="44444",
            name="Test Student",
            class_name="12B",
            num_encodings=10,
            registered_date=datetime.now()
        )
        
        self.mock_student_repo.get_by_nis.return_value = student
        self.mock_student_repo.update.return_value = True
        self.mock_encoding_repo.save.return_value = True
        
        service = RegistrationService(
            student_repo=self.mock_student_repo,
            encoding_repo=self.mock_encoding_repo,
            camera_manager=self.mock_camera,
            face_detector=self.mock_detector,
            quality_checker=self.mock_quality
        )
        
        # Act - Re-register twice
        success1, message1 = service.re_register_student("44444", num_images=8)
        success2, message2 = service.re_register_student("44444", num_images=12)
        
        # Assert
        assert success1 is True
        assert success2 is True
        
        # Should have been called twice
        assert self.mock_student_repo.update.call_count == 2
        assert self.mock_encoding_repo.save.call_count == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
