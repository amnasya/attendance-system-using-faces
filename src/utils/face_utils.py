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
        # Load Haar Cascade for face detection (primary method)
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        # Also load alternative cascade for better detection
        self.face_cascade_alt = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_alt2.xml'
        )
        
        logger.info("FaceDetector initialized with OpenCV Haar Cascade")
    
    def _filter_overlapping_faces(self, faces: List[Tuple[int, int, int, int]], 
                                  overlap_threshold: float = 0.3) -> List[Tuple[int, int, int, int]]:
        """
        Filter out overlapping face detections, keeping the larger/more confident ones
        
        Args:
            faces: List of face locations as (x, y, w, h)
            overlap_threshold: IoU threshold for considering faces as overlapping
        
        Returns:
            Filtered list of face locations
        """
        if len(faces) <= 1:
            return faces
        
        # Sort by area (larger faces first)
        faces_sorted = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
        
        filtered_faces = []
        for face in faces_sorted:
            x1, y1, w1, h1 = face
            
            # Check if this face overlaps significantly with any already accepted face
            is_duplicate = False
            for accepted_face in filtered_faces:
                x2, y2, w2, h2 = accepted_face
                
                # Calculate intersection over union (IoU)
                x_left = max(x1, x2)
                y_top = max(y1, y2)
                x_right = min(x1 + w1, x2 + w2)
                y_bottom = min(y1 + h1, y2 + h2)
                
                if x_right > x_left and y_bottom > y_top:
                    intersection_area = (x_right - x_left) * (y_bottom - y_top)
                    area1 = w1 * h1
                    area2 = w2 * h2
                    union_area = area1 + area2 - intersection_area
                    
                    iou = intersection_area / union_area if union_area > 0 else 0
                    
                    if iou > overlap_threshold:
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                filtered_faces.append(face)
        
        return filtered_faces
    
    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Detect face locations in an image with enhanced sensitivity
        
        Args:
            image: Image in RGB format (numpy array)
        
        Returns:
            List of face locations as (x, y, w, h) tuples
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
            
            # Apply histogram equalization for better contrast
            gray = cv2.equalizeHist(gray)
            
            # Strict detection parameters to reduce false positives
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,   # Standard
                minNeighbors=6,    # More strict to reduce false positives
                minSize=(80, 80),  # Larger minimum for real faces
                maxSize=(300, 300), # Reasonable maximum
                flags=cv2.CASCADE_SCALE_IMAGE
            )
            
            # If no faces found, try slightly more lenient (but still strict)
            if len(faces) == 0:
                faces = self.face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.15,
                    minNeighbors=5,
                    minSize=(60, 60),
                    maxSize=(350, 350),
                    flags=cv2.CASCADE_SCALE_IMAGE
                )
            
            # Strict validation to reduce false positives
            face_locations = []
            image_height, image_width = gray.shape
            
            for (x, y, w, h) in faces:
                # Check aspect ratio (faces are roughly square)
                aspect_ratio = w / h if h > 0 else 0
                if not (0.8 <= aspect_ratio <= 1.2):  # Very strict for real faces
                    continue
                
                # Check minimum size (real faces should be reasonably sized)
                if w < 80 or h < 80:
                    continue
                
                # Check maximum size
                if w > 350 or h > 350:
                    continue
                
                # Check if face is in reasonable position (not at extreme edges)
                # This helps filter out false positives at image borders
                margin = 20
                if x < margin or y < margin:
                    continue
                if x + w > image_width - margin or y + h > image_height - margin:
                    continue
                
                face_locations.append((x, y, w, h))
            
            # Remove overlapping faces (keep larger ones)
            if len(face_locations) > 1:
                face_locations = self._filter_overlapping_faces(face_locations)
            
            if len(face_locations) > 0:
                logger.debug(f"Detected {len(face_locations)} valid face(s) in image")
            
            return face_locations
            
        except Exception as e:
            logger.error(f"Error detecting faces: {e}", exc_info=True)
            return []
    
    def generate_encoding(self, image: np.ndarray, 
                         face_location: Optional[Tuple[int, int, int, int]] = None) -> Optional[np.ndarray]:
        """
        Generate face encoding from an image
        
        Args:
            image: Image in RGB format (numpy array)
            face_location: Optional face location as (x, y, w, h).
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
            # face_location format: (x, y, w, h)
            x, y, w, h = face_location
            face_image = image[y:y+h, x:x+w]
            
            # Convert to grayscale
            if len(face_image.shape) == 3:
                face_gray = cv2.cvtColor(face_image, cv2.COLOR_RGB2GRAY)
            else:
                face_gray = face_image
            
            # Resize to standard size
            face_resized = cv2.resize(face_gray, (100, 100))
            
            # Apply histogram equalization for better contrast
            face_equalized = cv2.equalizeHist(face_resized)
            
            # Flatten to create encoding
            encoding = face_equalized.flatten().astype(np.float64)
            
            # Normalize to 0-1 range
            encoding = encoding / 255.0
            
            # Subtract mean and divide by std for better discrimination
            mean = np.mean(encoding)
            std = np.std(encoding)
            if std > 1e-10:  # Avoid division by zero
                encoding = (encoding - mean) / std
            else:
                # If std is too small, just use normalized values
                logger.warning("Standard deviation too small, using normalized values only")
            
            # Check for NaN or Inf
            if np.any(np.isnan(encoding)) or np.any(np.isinf(encoding)):
                logger.error("Encoding contains NaN or Inf values!")
                return None
            
            return encoding
            
        except Exception as e:
            logger.error(f"Error generating face encoding: {e}", exc_info=True)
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
            face_location: Face location as (x, y, w, h)
            label: Optional label to display above box
            color: Box color as (B, G, R) tuple
            thickness: Line thickness
        
        Returns:
            Image with drawn box
        """
        x, y, w, h = face_location
        
        # Draw rectangle
        cv2.rectangle(image, (x, y), (x+w, y+h), color, thickness)
        
        # Draw label if provided
        if label:
            # Draw filled rectangle for text background
            cv2.rectangle(image, (x, y - 35), (x+w, y), color, cv2.FILLED)
            # Draw text
            cv2.putText(image, label, (x + 6, y - 6), 
                       cv2.FONT_HERSHEY_DUPLEX, 0.6, (255, 255, 255), 1)
        
        return image


class QualityChecker:
    """Check image quality for face recognition"""
    
    def __init__(self):
        """Initialize quality checker with config values"""
        self.min_face_size = config.get('quality.min_face_size', 50)  # Reduced from 100
        self.blur_threshold = config.get('quality.blur_threshold', 50)  # Reduced from 100
        self.brightness_range = config.get('quality.brightness_range', [30, 220])  # Expanded from [50, 200]
    
    def check_face_size(self, face_location: Tuple[int, int, int, int]) -> bool:
        """
        Check if face is large enough
        
        Args:
            face_location: Face location as (x, y, w, h)
        
        Returns:
            True if face size is acceptable
        """
        x, y, w, h = face_location
        min_dimension = min(w, h)
        
        return min_dimension >= self.min_face_size
    
    def check_blur(self, image: np.ndarray, face_location: Tuple[int, int, int, int]) -> bool:
        """
        Check if face region is blurry using Laplacian variance
        
        Args:
            image: Image in BGR or grayscale format
            face_location: Face location as (x, y, w, h)
        
        Returns:
            True if image is not too blurry
        """
        x, y, w, h = face_location
        
        # Extract face region
        face_region = image[y:y+h, x:x+w]
        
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
            face_location: Face location as (x, y, w, h)
        
        Returns:
            True if brightness is in acceptable range
        """
        x, y, w, h = face_location
        
        # Extract face region
        face_region = image[y:y+h, x:x+w]
        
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
