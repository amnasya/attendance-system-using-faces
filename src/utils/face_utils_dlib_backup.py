"""Face detection and processing utilities for FASS"""

import face_recognition
import numpy as np
import cv2
from typing import List, Tuple, Optional
import logging
from .config import config


logger = logging.getLogger(__name__)


class FaceDetector:
    """Face detection and encoding utilities"""
    
    def __init__(self, model: Optional[str] = None, num_jitters: Optional[int] = None):
        """
        Initialize face detector
        
        Args:
            model: Detection model - 'hog' (faster, CPU) or 'cnn' (accurate, GPU)
            num_jitters: Number of times to re-sample face for encoding
        """
        self.model = model if model is not None else config.get('recognition.model', 'hog')
        self.num_jitters = num_jitters if num_jitters is not None else config.get('recognition.num_jitters', 1)
        
        # Validate model
        if self.model not in ['hog', 'cnn']:
            logger.warning(f"Invalid model '{self.model}', defaulting to 'hog'")
            self.model = 'hog'
        
        logger.info(f"FaceDetector initialized with model={self.model}, num_jitters={self.num_jitters}")
    
    def _preprocess_image(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Preprocess image to ensure it's in the correct format for face_recognition
        
        Args:
            image: Input image
        
        Returns:
            Preprocessed image or None if invalid
        """
        try:
            # Validate image
            if image is None or image.size == 0:
                logger.warning("Invalid image: empty or None")
                return None
            
            # Ensure image is a numpy array
            if not isinstance(image, np.ndarray):
                logger.error(f"Invalid image type: {type(image)}. Expected numpy.ndarray")
                return None
            
            # Log original image properties for debugging
            logger.debug(f"Original image - shape: {image.shape}, dtype: {image.dtype}, contiguous: {image.flags['C_CONTIGUOUS']}, strides: {image.strides}")
            
            # Handle grayscale images - convert to RGB
            if len(image.shape) == 2:
                logger.debug("Converting grayscale image to RGB")
                image = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
            
            # Ensure image has correct shape (height, width, channels)
            if len(image.shape) != 3:
                logger.error(f"Invalid image shape: {image.shape}. Expected (height, width, 3)")
                return None
            
            # Handle RGBA images - convert to RGB
            if image.shape[2] == 4:
                logger.debug("Converting RGBA image to RGB")
                image = cv2.cvtColor(image, cv2.COLOR_RGBA2RGB)
            elif image.shape[2] != 3:
                logger.error(f"Invalid number of channels: {image.shape[2]}. Expected 3 (RGB)")
                return None
            
            # Ensure image is 8-bit unsigned integer
            if image.dtype != np.uint8:
                logger.warning(f"Converting image from {image.dtype} to uint8")
                # Normalize to 0-255 range if needed
                if image.max() <= 1.0:
                    image = (image * 255).astype(np.uint8)
                else:
                    image = np.clip(image, 0, 255).astype(np.uint8)
            
            # CRITICAL FIX: Use PIL to ensure proper image format for dlib
            # This is a workaround for dlib installation issues on Windows
            try:
                from PIL import Image
                
                # Convert numpy array to PIL Image and back
                # This ensures the image is in a format dlib definitely accepts
                pil_image = Image.fromarray(image, mode='RGB')
                new_image = np.array(pil_image, dtype=np.uint8)
                
                logger.debug(f"Converted through PIL - shape: {new_image.shape}, dtype: {new_image.dtype}")
                
            except Exception as pil_error:
                logger.warning(f"PIL conversion failed: {pil_error}, using direct array copy")
                # Fallback: Create a completely new array with proper memory layout
                height, width, channels = image.shape
                new_image = np.empty((height, width, channels), dtype=np.uint8, order='C')
                new_image[:] = image
            
            # Ensure contiguous
            if not new_image.flags['C_CONTIGUOUS']:
                new_image = np.ascontiguousarray(new_image, dtype=np.uint8)
            
            # Final validation
            assert new_image.dtype == np.uint8, f"Final dtype check failed: {new_image.dtype}"
            assert len(new_image.shape) == 3, f"Final shape check failed: {new_image.shape}"
            assert new_image.shape[2] == 3, f"Final channel check failed: {new_image.shape[2]}"
            assert new_image.flags['C_CONTIGUOUS'], "Final contiguous check failed"
            
            logger.debug(f"Preprocessed image - shape: {new_image.shape}, dtype: {new_image.dtype}, contiguous: {new_image.flags['C_CONTIGUOUS']}, strides: {new_image.strides}")
            
            return new_image
            
        except Exception as e:
            logger.error(f"Error preprocessing image: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Detect face locations in an image
        
        Args:
            image: Image in RGB format (numpy array)
        
        Returns:
            List of face locations as (top, right, bottom, left) tuples
        """
        try:
            # Validate and preprocess image
            processed_image = self._preprocess_image(image)
            if processed_image is None:
                logger.error("Image preprocessing failed")
                return []
            
            # Double-check image format before calling face_recognition
            if processed_image.dtype != np.uint8:
                logger.error(f"Image dtype is {processed_image.dtype}, expected uint8")
                return []
            
            if len(processed_image.shape) != 3 or processed_image.shape[2] != 3:
                logger.error(f"Image shape is {processed_image.shape}, expected (H, W, 3)")
                return []
            
            # Try multiple approaches to work around dlib issues
            
            # Approach 1: Try converting to grayscale first (dlib works better with grayscale)
            try:
                import dlib
                detector = dlib.get_frontal_face_detector()
                
                # Convert to grayscale for detection (dlib's HOG detector works on grayscale)
                gray_image = cv2.cvtColor(processed_image, cv2.COLOR_RGB2GRAY)
                
                # Detect faces using dlib on grayscale
                dlib_rects = detector(gray_image, 1)
                
                # Convert dlib rectangles to face_recognition format (top, right, bottom, left)
                face_locations = []
                for rect in dlib_rects:
                    top = rect.top()
                    right = rect.right()
                    bottom = rect.bottom()
                    left = rect.left()
                    face_locations.append((top, right, bottom, left))
                
                logger.debug(f"Detected {len(face_locations)} face(s) using dlib on grayscale")
                return face_locations
                
            except Exception as gray_error:
                logger.warning(f"Grayscale dlib detection failed: {gray_error}")
                
                # Approach 2: Try dlib on RGB directly
                try:
                    dlib_rects = detector(processed_image, 1)
                    face_locations = []
                    for rect in dlib_rects:
                        face_locations.append((rect.top(), rect.right(), rect.bottom(), rect.left()))
                    logger.debug(f"Detected {len(face_locations)} face(s) using dlib on RGB")
                    return face_locations
                except Exception as rgb_error:
                    logger.warning(f"RGB dlib detection failed: {rgb_error}")
                    
                    # Approach 3: Fallback to face_recognition wrapper
                    try:
                        face_locations = face_recognition.face_locations(processed_image, model=self.model)
                        logger.debug(f"Detected {len(face_locations)} face(s) using face_recognition wrapper")
                        return face_locations
                    except Exception as wrapper_error:
                        logger.error(f"All detection methods failed. Last error: {wrapper_error}")
                        return []
            
        except Exception as e:
            logger.error(f"Error detecting faces: {e}")
            logger.error(f"Processed image info - shape: {processed_image.shape if 'processed_image' in locals() else 'N/A'}, dtype: {processed_image.dtype if 'processed_image' in locals() else 'N/A'}")
            return []
    
    def generate_encoding(self, image: np.ndarray, 
                         face_location: Optional[Tuple[int, int, int, int]] = None) -> Optional[np.ndarray]:
        """
        Generate face encoding from an image
        
        Args:
            image: Image in RGB format (numpy array)
            face_location: Optional face location as (top, right, bottom, left).
                          If None, will detect face automatically
        
        Returns:
            Face encoding as numpy array or None if no face found
        """
        try:
            # Validate and preprocess image
            image = self._preprocess_image(image)
            if image is None:
                return None
            
            # If face location not provided, detect it
            if face_location is None:
                face_locations = self.detect_faces(image)
                if not face_locations:
                    logger.warning("No face detected in image for encoding")
                    return None
                face_location = face_locations[0]  # Use first detected face
            
            # Generate encoding
            encodings = face_recognition.face_encodings(
                image, 
                known_face_locations=[face_location],
                num_jitters=self.num_jitters
            )
            
            if not encodings:
                logger.warning("Failed to generate encoding for detected face")
                return None
            
            return encodings[0]
            
        except Exception as e:
            logger.error(f"Error generating face encoding: {e}")
            return None
    
    def generate_encodings_batch(self, image: np.ndarray, 
                                 face_locations: Optional[List[Tuple[int, int, int, int]]] = None) -> List[np.ndarray]:
        """
        Generate face encodings for multiple faces in an image
        
        Args:
            image: Image in RGB format (numpy array)
            face_locations: Optional list of face locations. If None, will detect automatically
        
        Returns:
            List of face encodings
        """
        try:
            # Validate and preprocess image
            image = self._preprocess_image(image)
            if image is None:
                return []
            
            # If face locations not provided, detect them
            if face_locations is None:
                face_locations = self.detect_faces(image)
                if not face_locations:
                    logger.warning("No faces detected in image")
                    return []
            
            # Generate encodings for all faces
            encodings = face_recognition.face_encodings(
                image,
                known_face_locations=face_locations,
                num_jitters=self.num_jitters
            )
            
            logger.debug(f"Generated {len(encodings)} encoding(s)")
            return encodings
            
        except Exception as e:
            logger.error(f"Error generating batch encodings: {e}")
            return []
    
    def compare_faces(self, known_encodings: List[np.ndarray], 
                     face_encoding: np.ndarray,
                     tolerance: Optional[float] = None) -> List[bool]:
        """
        Compare a face encoding against known encodings
        
        Args:
            known_encodings: List of known face encodings
            face_encoding: Face encoding to compare
            tolerance: How much distance between faces to consider a match (lower = stricter)
        
        Returns:
            List of boolean values indicating matches
        """
        if tolerance is None:
            tolerance = config.get('recognition.tolerance', 0.6)
        
        try:
            matches = face_recognition.compare_faces(
                known_encodings,
                face_encoding,
                tolerance=tolerance
            )
            return matches
            
        except Exception as e:
            logger.error(f"Error comparing faces: {e}")
            return [False] * len(known_encodings)
    
    def face_distance(self, known_encodings: List[np.ndarray], 
                     face_encoding: np.ndarray) -> np.ndarray:
        """
        Calculate distance between face encodings
        
        Args:
            known_encodings: List of known face encodings
            face_encoding: Face encoding to compare
        
        Returns:
            Array of distances (lower = more similar)
        """
        try:
            distances = face_recognition.face_distance(known_encodings, face_encoding)
            return distances
            
        except Exception as e:
            logger.error(f"Error calculating face distances: {e}")
            return np.array([1.0] * len(known_encodings))
    
    def draw_face_box(self, image: np.ndarray, 
                     face_location: Tuple[int, int, int, int],
                     label: str = "",
                     color: Tuple[int, int, int] = (0, 255, 0),
                     thickness: int = 2) -> np.ndarray:
        """
        Draw bounding box around detected face
        
        Args:
            image: Image in BGR format (for OpenCV display)
            face_location: Face location as (top, right, bottom, left)
            label: Optional label to display above box
            color: Box color as (B, G, R) tuple
            thickness: Line thickness
        
        Returns:
            Image with drawn box
        """
        top, right, bottom, left = face_location
        
        # Draw rectangle
        cv2.rectangle(image, (left, top), (right, bottom), color, thickness)
        
        # Draw label if provided
        if label:
            # Draw filled rectangle for text background
            cv2.rectangle(image, (left, top - 35), (right, top), color, cv2.FILLED)
            # Draw text
            cv2.putText(image, label, (left + 6, top - 6), 
                       cv2.FONT_HERSHEY_DUPLEX, 0.6, (255, 255, 255), 1)
        
        return image


class QualityChecker:
    """Check image quality for face recognition"""
    
    def __init__(self):
        """Initialize quality checker with config values"""
        self.min_face_size = config.get('quality.min_face_size', 100)
        self.blur_threshold = config.get('quality.blur_threshold', 100)
        self.brightness_range = config.get('quality.brightness_range', [50, 200])
    
    def check_face_size(self, face_location: Tuple[int, int, int, int]) -> bool:
        """
        Check if face is large enough
        
        Args:
            face_location: Face location as (top, right, bottom, left)
        
        Returns:
            True if face size is acceptable
        """
        top, right, bottom, left = face_location
        width = right - left
        height = bottom - top
        min_dimension = min(width, height)
        
        return min_dimension >= self.min_face_size
    
    def check_blur(self, image: np.ndarray, face_location: Tuple[int, int, int, int]) -> bool:
        """
        Check if face region is blurry using Laplacian variance
        
        Args:
            image: Image in BGR or grayscale format
            face_location: Face location as (top, right, bottom, left)
        
        Returns:
            True if image is not too blurry
        """
        top, right, bottom, left = face_location
        
        # Extract face region
        face_region = image[top:bottom, left:right]
        
        # Convert to grayscale if needed
        if len(face_region.shape) == 3:
            face_region = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
        
        # Calculate Laplacian variance
        laplacian_var = cv2.Laplacian(face_region, cv2.CV_64F).var()
        
        return laplacian_var >= self.blur_threshold
    
    def check_brightness(self, image: np.ndarray, face_location: Tuple[int, int, int, int]) -> bool:
        """
        Check if face region has acceptable brightness
        
        Args:
            image: Image in BGR format
            face_location: Face location as (top, right, bottom, left)
        
        Returns:
            True if brightness is in acceptable range
        """
        top, right, bottom, left = face_location
        
        # Extract face region
        face_region = image[top:bottom, left:right]
        
        # Convert to grayscale
        if len(face_region.shape) == 3:
            face_region = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
        
        # Calculate mean brightness
        mean_brightness = np.mean(face_region)
        
        return self.brightness_range[0] <= mean_brightness <= self.brightness_range[1]
    
    def check_quality(self, image: np.ndarray, face_location: Tuple[int, int, int, int]) -> Tuple[bool, str]:
        """
        Perform comprehensive quality check
        
        Args:
            image: Image in BGR format
            face_location: Face location as (top, right, bottom, left)
        
        Returns:
            Tuple of (is_good_quality, reason_if_bad)
        """
        # Check face size
        if not self.check_face_size(face_location):
            return False, "Face too small"
        
        # Check blur
        if not self.check_blur(image, face_location):
            return False, "Image too blurry"
        
        # Check brightness
        if not self.check_brightness(image, face_location):
            return False, "Poor lighting conditions"
        
        return True, "Good quality"
