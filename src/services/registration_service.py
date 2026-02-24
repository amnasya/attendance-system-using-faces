"""Registration service for student registration workflow"""

import logging
import time
from typing import List, Optional, Tuple
import numpy as np

from src.models.student import Student
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.camera import CameraManager
from src.utils.face_utils import FaceDetector, QualityChecker
from src.utils.config import config


logger = logging.getLogger(__name__)


class RegistrationService:
    """Service for handling student registration with facial data"""
    
    def __init__(self, 
                 student_repo: Optional[StudentRepository] = None,
                 encoding_repo: Optional[EncodingRepository] = None,
                 camera_manager: Optional[CameraManager] = None,
                 face_detector: Optional[FaceDetector] = None,
                 quality_checker: Optional[QualityChecker] = None):
        """
        Initialize registration service
        
        Args:
            student_repo: Student repository instance
            encoding_repo: Encoding repository instance
            camera_manager: Camera manager instance
            face_detector: Face detector instance
            quality_checker: Quality checker instance
        """
        self.student_repo = student_repo or StudentRepository()
        self.encoding_repo = encoding_repo or EncodingRepository()
        self.camera_manager = camera_manager or CameraManager()
        self.face_detector = face_detector or FaceDetector()
        self.quality_checker = quality_checker or QualityChecker()
        
        # Get configuration
        self.min_images = config.get('registration.min_images', 10)
        
        logger.info("RegistrationService initialized")
    
    def validate_student_data(self, name: str, nis: str, class_name: str) -> Tuple[bool, str]:
        """
        Validate student registration data
        
        Args:
            name: Student name
            nis: Student identification number
            class_name: Student class
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Validate name
        if not name or not name.strip():
            return False, "Name cannot be empty"
        
        if len(name.strip()) < 2:
            return False, "Name must be at least 2 characters"
        
        # Validate NIS
        if not nis or not nis.strip():
            return False, "NIS cannot be empty"
        
        if len(nis.strip()) < 3:
            return False, "NIS must be at least 3 characters"
        
        # Validate class name
        if not class_name or not class_name.strip():
            return False, "Class name cannot be empty"
        
        # Check if student already exists
        if self.student_repo.exists(nis.strip()):
            return False, f"Student with NIS {nis.strip()} already exists"
        
        return True, ""
    
    def capture_images(self, nis: str, num_images: Optional[int] = None) -> Tuple[List[np.ndarray], str]:
        """
        Capture multiple facial images from camera
        
        Args:
            nis: Student identification number (for logging)
            num_images: Number of images to capture (uses config if None)
        
        Returns:
            Tuple of (list of captured images in RGB format, error_message)
        """
        if num_images is None:
            num_images = self.min_images
        
        captured_images = []
        error_message = ""
        
        try:
            # Initialize camera if not already initialized
            if not self.camera_manager.is_initialized():
                if not self.camera_manager.initialize():
                    return [], "Failed to initialize camera"
            
            logger.info(f"Starting image capture for student {nis}, target: {num_images} images")
            
            # Capture images with quality checks
            attempts = 0
            max_attempts = num_images * 5  # Allow some failed attempts
            
            while len(captured_images) < num_images and attempts < max_attempts:
                attempts += 1
                
                # Capture frame
                frame = self.camera_manager.capture_frame()
                if frame is None:
                    logger.warning(f"Failed to capture frame (attempt {attempts})")
                    time.sleep(0.1)
                    continue
                
                # Preprocess frame (convert to RGB)
                rgb_frame = self.camera_manager.preprocess_frame(frame, convert_to_rgb=True)
                
                # Detect faces
                face_locations = self.face_detector.detect_faces(rgb_frame)
                
                if not face_locations:
                    logger.debug(f"No face detected (attempt {attempts})")
                    time.sleep(0.1)
                    continue
                
                if len(face_locations) > 1:
                    logger.warning(f"Multiple faces detected (attempt {attempts}), skipping")
                    time.sleep(0.1)
                    continue
                
                # Check image quality
                face_location = face_locations[0]
                is_good_quality, quality_reason = self.quality_checker.check_quality(frame, face_location)
                
                if not is_good_quality:
                    logger.debug(f"Poor quality image: {quality_reason} (attempt {attempts})")
                    time.sleep(0.1)
                    continue
                
                # Good quality image with single face - add to collection
                captured_images.append(rgb_frame)
                logger.info(f"Captured image {len(captured_images)}/{num_images}")
                
                # Small delay between captures to get variety
                time.sleep(0.2)
            
            if len(captured_images) < num_images:
                error_message = f"Only captured {len(captured_images)}/{num_images} images after {attempts} attempts"
                logger.warning(error_message)
                return captured_images, error_message
            
            logger.info(f"Successfully captured {len(captured_images)} images for student {nis}")
            return captured_images, ""
            
        except Exception as e:
            error_message = f"Error during image capture: {e}"
            logger.error(error_message)
            return captured_images, error_message
    
    def generate_encodings(self, images: List[np.ndarray]) -> Tuple[List[np.ndarray], str]:
        """
        Generate face encodings from captured images
        
        Args:
            images: List of images in RGB format
        
        Returns:
            Tuple of (list of face encodings, error_message)
        """
        if not images:
            return [], "No images provided for encoding generation"
        
        encodings = []
        error_message = ""
        
        try:
            logger.info(f"Generating encodings from {len(images)} images")
            
            for i, image in enumerate(images):
                # Detect face in image
                face_locations = self.face_detector.detect_faces(image)
                
                if not face_locations:
                    logger.warning(f"No face detected in image {i+1}")
                    continue
                
                # Use first detected face
                face_location = face_locations[0]
                
                # Generate encoding
                encoding = self.face_detector.generate_encoding(image, face_location)
                
                if encoding is not None:
                    encodings.append(encoding)
                    logger.debug(f"Generated encoding {len(encodings)} from image {i+1}")
                else:
                    logger.warning(f"Failed to generate encoding from image {i+1}")
            
            if not encodings:
                error_message = "Failed to generate any encodings from provided images"
                logger.error(error_message)
                return [], error_message
            
            logger.info(f"Successfully generated {len(encodings)} encodings")
            return encodings, ""
            
        except Exception as e:
            error_message = f"Error generating encodings: {e}"
            logger.error(error_message)
            return encodings, error_message
    
    def save_student_data(self, student: Student, encodings: List[np.ndarray]) -> Tuple[bool, str]:
        """
        Save student data and encodings to storage
        
        Args:
            student: Student object
            encodings: List of face encodings
        
        Returns:
            Tuple of (success, error_message)
        """
        if not encodings:
            return False, "No encodings provided"
        
        try:
            logger.info(f"Saving data for student {student.nis}")
            
            # Update student with encoding count
            student.num_encodings = len(encodings)
            
            # Save student to database
            self.student_repo.create(student)
            logger.info(f"Student {student.nis} saved to database")
            
            # Save encodings to file
            success = self.encoding_repo.save(student.nis, encodings)
            
            if not success:
                # Rollback: delete student from database
                self.student_repo.delete(student.nis)
                return False, "Failed to save encodings"
            
            logger.info(f"Encodings saved for student {student.nis}")
            return True, ""
            
        except ValueError as e:
            # Student already exists or validation error
            return False, str(e)
        
        except Exception as e:
            error_message = f"Error saving student data: {e}"
            logger.error(error_message)
            
            # Attempt cleanup
            try:
                self.student_repo.delete(student.nis)
                self.encoding_repo.delete(student.nis)
            except:
                pass
            
            return False, error_message
    
    def register_student(self, name: str, nis: str, class_name: str, 
                        num_images: Optional[int] = None) -> Tuple[bool, str]:
        """
        Complete student registration workflow
        
        Args:
            name: Student name
            nis: Student identification number
            class_name: Student class
            num_images: Number of images to capture (uses config if None)
        
        Returns:
            Tuple of (success, message)
        """
        start_time = time.time()
        
        # Step 1: Validate input data
        is_valid, error_msg = self.validate_student_data(name, nis, class_name)
        if not is_valid:
            logger.warning(f"Validation failed: {error_msg}")
            return False, error_msg
        
        logger.info(f"Starting registration for student: {name} (NIS: {nis})")
        
        # Step 2: Capture facial images
        images, error_msg = self.capture_images(nis, num_images)
        if not images or len(images) < (num_images or self.min_images):
            return False, error_msg or "Failed to capture sufficient images"
        
        # Step 3: Generate face encodings
        encodings, error_msg = self.generate_encodings(images)
        if not encodings:
            return False, error_msg or "Failed to generate face encodings"
        
        # Step 4: Create student object
        student = Student(
            nis=nis.strip(),
            name=name.strip(),
            class_name=class_name.strip(),
            num_encodings=len(encodings)
        )
        
        # Step 5: Save student data and encodings
        success, error_msg = self.save_student_data(student, encodings)
        
        if not success:
            return False, error_msg
        
        elapsed_time = time.time() - start_time
        logger.info(f"Registration completed for {name} in {elapsed_time:.2f} seconds")
        
        return True, f"Successfully registered {name} with {len(encodings)} face encodings"
    
    def re_register_student(self, nis: str, num_images: Optional[int] = None) -> Tuple[bool, str]:
        """
        Re-register existing student with new facial images
        Allows updating face encodings when student's appearance changes
        
        Args:
            nis: Student identification number
            num_images: Number of images to capture (uses config if None)
        
        Returns:
            Tuple of (success, message)
        """
        start_time = time.time()
        
        # Check if student exists
        student = self.student_repo.get_by_nis(nis)
        if not student:
            logger.warning(f"Re-registration failed: Student {nis} not found")
            return False, f"Student with NIS {nis} not found"
        
        logger.info(f"Starting re-registration for student: {student.name} (NIS: {nis})")
        
        # Step 1: Capture new facial images
        images, error_msg = self.capture_images(nis, num_images)
        if not images or len(images) < (num_images or self.min_images):
            return False, error_msg or "Failed to capture sufficient images"
        
        # Step 2: Generate new face encodings
        encodings, error_msg = self.generate_encodings(images)
        if not encodings:
            return False, error_msg or "Failed to generate face encodings"
        
        # Step 3: Update student with new encoding count
        student.num_encodings = len(encodings)
        
        # Step 4: Save new encodings (this will overwrite old ones)
        success = self.encoding_repo.save(nis, encodings)
        
        if not success:
            return False, "Failed to save new encodings"
        
        # Step 5: Update student record in database
        success = self.student_repo.update(student)
        
        if not success:
            return False, "Failed to update student record"
        
        elapsed_time = time.time() - start_time
        logger.info(f"Re-registration completed for {student.name} in {elapsed_time:.2f} seconds")
        
        return True, f"Successfully re-registered {student.name} with {len(encodings)} new face encodings"
    
    def cleanup(self):
        """Release resources"""
        if self.camera_manager:
            self.camera_manager.release()
        logger.info("RegistrationService cleanup completed")
