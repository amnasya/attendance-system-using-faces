"""Face detection and processing utilities using OpenCV (no dlib required)"""

import cv2
import numpy as np
from typing import List, Tuple, Optional
import logging
from .config import config


logger = logging.getLogger(__name__)


class FaceDetector:
    """Face detection and encoding utilities using OpenCV"""
    
    def __init__(self, model: Optional[str] = None, num_jitters: Optional[int] = None):
        """
        Initialize face detector
        
        Args:
            model: Detection model (ignored, using OpenCV Haar Cascade)
            num_jitters: Number of times to re-sample face for encoding (ignored)
        """
        # Load Haar Cascade for face detection
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        # Initialize LBPH Face Recognizer for encoding
        self.face_recognizer = cv2.face.LBPHFaceRecognizer_create()
        
        logger.info("FaceDetector initialized with OpenCV Haar Cascade")
    
    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Detect face locations in an image
        
        Args:
            image: Image in RGB format (numpy array)
        
        Returns:
            List of face locations as (top, right, bottom, left) tuples
        """
        try:
            # Validate image
            if image is None or image.size == 0:
                logger.warning("Invalid image: empty or None")
                return []
            
            # Convert RGB to grayscale for detection
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            else:
                gray = image
            
            # Detect faces
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )
            
            # Convert from (x, y, w, h) to (top, right, bottom, left)
            face_locations = []
            for (x, y, w, h) in faces:
                top = y
                right = x + w
                bottom = y + h
                left = x
                face_locations.append((top, right, bottom, left))
            
            logger.debug(f"Detected {len(face_locations)} face(s) in image")
            return face_locations
            
        except Exception as e:
            logger.error(f"Error detecting faces: {e}")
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
            # If face location not provided, detect it
            if face_location is None:
                face_locations = self.detect_faces(image)
                if not face_locations:
                    logger.warning("No face detected in image for encoding")
                    return None
                face_location = face_locations[0]  # Use first detected face
            
            # Extract face region
            top, right, bottom, left = face_location
            face_image = image[top:bottom, left:right]
            
            # Convert to grayscale
            if len(face_image.shape) == 3:
                face_gray = cv2.cvtColor(face_image, cv2.COLOR_RGB2GRAY)
            else:
                face_gray = face_image
            
            # Resize to standard size
            face_resized = cv2.resize(face_gray, (100, 100))
            
            # Flatten to create encoding
            encoding = face_resized.flatten().astype(np.float64)
            
            # Normalize
            encoding = encoding / 255.0
            
            return encoding
            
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
            # If face locations not provided, detect them
            if face_locations is None:
                face_locations = self.detect_faces(image)
                if not face_locations:
                    logger.warning("No faces detected in image")
                    return []
            
            # Generate encodings for all faces
            encodings = []
            for face_location in face_locations:
                encoding = self.generate_encoding(image, face_location)
                if encoding is not None:
                    encodings.append(encoding)
            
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
            matches = []
            for known_encoding in known_encodings:
                # Calculate Euclidean distance
                distance = np.linalg.norm(known_encoding - face_encoding)
                # Convert to similarity (inverse of distance)
                matches.append(distance < tolerance)
            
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
            distances = []
            for known_encoding in known_encodings:
                distance = np.linalg.norm(known_encoding - face_encoding)
                distances.append(distance)
            
            return np.array(distances)
            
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
