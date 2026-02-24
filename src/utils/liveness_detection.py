"""Liveness detection utilities to prevent spoofing attacks"""

import cv2
import numpy as np
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class LivenessDetector:
    """Detect if a face is from a live person or a photo/video"""
    
    def __init__(self):
        """Initialize liveness detector"""
        # Thresholds for liveness detection
        self.texture_threshold = 0.5  # Texture analysis threshold
        self.motion_threshold = 5.0   # Motion detection threshold
        self.blink_threshold = 0.2    # Eye aspect ratio threshold for blink
        
        # History for motion detection
        self.previous_frame = None
        self.motion_history = []
        self.max_history = 10
        
        logger.info("LivenessDetector initialized")
    
    def check_texture(self, face_region: np.ndarray) -> Tuple[bool, float]:
        """
        Check texture patterns to detect printed photos
        Photos typically have less texture variation than real faces
        
        Args:
            face_region: Face region in BGR format
        
        Returns:
            Tuple of (is_live, texture_score)
        """
        try:
            # Ensure face region has valid size
            if face_region.size == 0:
                return False, 0.0
            
            # Convert to grayscale
            if len(face_region.shape) == 3:
                gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
            else:
                gray = face_region
            
            # Calculate Local Binary Pattern (LBP) for texture analysis
            # Real faces have more complex texture patterns
            lbp = self._calculate_lbp(gray)
            
            if lbp.size == 0:
                # LBP calculation failed
                return False, 0.0
            
            # Calculate texture variance - normalize by max possible std
            texture_std = float(np.std(lbp))
            texture_score = texture_std / 255.0
            
            is_live = texture_score > self.texture_threshold
            
            logger.debug(f"Texture check: score={texture_score:.3f}, is_live={is_live}")
            return is_live, texture_score
            
        except Exception as e:
            logger.error(f"Error in texture check: {e}", exc_info=True)
            return False, 0.0
    
    def check_motion(self, current_frame: np.ndarray, 
                    face_location: Tuple[int, int, int, int]) -> Tuple[bool, float]:
        """
        Check for natural motion patterns
        Real faces have subtle movements, photos are static
        
        Args:
            current_frame: Current frame in BGR format
            face_location: Face location as (top, right, bottom, left)
        
        Returns:
            Tuple of (is_live, motion_score)
        """
        try:
            top, right, bottom, left = face_location
            
            # Extract face region
            face_region = current_frame[top:bottom, left:right]
            
            # Convert to grayscale
            if len(face_region.shape) == 3:
                gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
            else:
                gray = face_region
            
            # If no previous frame, store and return inconclusive
            if self.previous_frame is None:
                self.previous_frame = gray.copy()
                return True, 0.0  # Assume live on first check
            
            # Ensure frames have the same size for comparison
            if self.previous_frame.shape != gray.shape:
                # Resize current frame to match previous frame size
                gray = cv2.resize(gray, (self.previous_frame.shape[1], self.previous_frame.shape[0]))
            
            # Calculate frame difference
            frame_diff = cv2.absdiff(self.previous_frame, gray)
            motion_score = float(np.mean(frame_diff))
            
            # Update history
            self.motion_history.append(motion_score)
            if len(self.motion_history) > self.max_history:
                self.motion_history.pop(0)
            
            # Update previous frame
            self.previous_frame = gray.copy()
            
            # Check if there's sufficient motion
            avg_motion = float(np.mean(self.motion_history)) if self.motion_history else 0.0
            is_live = avg_motion > self.motion_threshold
            
            logger.debug(f"Motion check: score={motion_score:.3f}, avg={avg_motion:.3f}, is_live={is_live}")
            return is_live, motion_score
            
        except Exception as e:
            logger.error(f"Error in motion check: {e}", exc_info=True)
            return False, 0.0
    
    def check_color_diversity(self, face_region: np.ndarray) -> Tuple[bool, float]:
        """
        Check color diversity in face region
        Real faces have more color variation than printed photos
        
        Args:
            face_region: Face region in BGR format
        
        Returns:
            Tuple of (is_live, diversity_score)
        """
        try:
            if len(face_region.shape) != 3:
                return False, 0.0
            
            # Ensure face_region is a numpy array
            if not isinstance(face_region, np.ndarray):
                return False, 0.0
            
            # Ensure face region has valid size
            if face_region.size == 0:
                return False, 0.0
            
            # Calculate color histogram for each channel
            hist_b = cv2.calcHist([face_region], [0], None, [256], [0, 256])
            hist_g = cv2.calcHist([face_region], [1], None, [256], [0, 256])
            hist_r = cv2.calcHist([face_region], [2], None, [256], [0, 256])
            
            # Calculate entropy (diversity) for each channel
            entropy_b = self._calculate_entropy(hist_b)
            entropy_g = self._calculate_entropy(hist_g)
            entropy_r = self._calculate_entropy(hist_r)
            
            # Average entropy
            diversity_score = float((entropy_b + entropy_g + entropy_r) / 3.0)
            
            # Real faces typically have entropy > 4.0
            is_live = diversity_score > 4.0
            
            logger.debug(f"Color diversity check: score={diversity_score:.3f}, is_live={is_live}")
            return is_live, diversity_score
            
        except Exception as e:
            logger.error(f"Error in color diversity check: {e}", exc_info=True)
            return False, 0.0
    
    def detect_liveness(self, frame: np.ndarray, 
                       face_location: Tuple[int, int, int, int],
                       use_motion: bool = True) -> Tuple[bool, dict]:
        """
        Comprehensive liveness detection
        
        Args:
            frame: Frame in BGR format
            face_location: Face location as (top, right, bottom, left)
            use_motion: Whether to use motion detection (requires multiple frames)
        
        Returns:
            Tuple of (is_live, scores_dict)
        """
        try:
            top, right, bottom, left = face_location
            face_region = frame[top:bottom, left:right]
            
            # Perform all checks
            texture_live, texture_score = self.check_texture(face_region)
            color_live, color_score = self.check_color_diversity(face_region)
            
            scores = {
                'texture': texture_score,
                'color_diversity': color_score,
                'motion': 0.0
            }
            
            # Motion check (if enabled)
            motion_live = True
            if use_motion:
                motion_live, motion_score = self.check_motion(frame, face_location)
                scores['motion'] = motion_score
            
            # Combine results - require at least 2 out of 3 checks to pass
            checks_passed = sum([texture_live, color_live, motion_live])
            is_live = checks_passed >= 2
            
            logger.info(f"Liveness detection: is_live={is_live}, checks_passed={checks_passed}/3")
            logger.debug(f"Scores: {scores}")
            
            return is_live, scores
            
        except Exception as e:
            logger.error(f"Error in liveness detection: {e}")
            return False, {}
    
    def reset(self):
        """Reset motion history"""
        self.previous_frame = None
        self.motion_history = []
        logger.debug("Liveness detector reset")
    
    def _calculate_lbp(self, gray_image: np.ndarray) -> np.ndarray:
        """
        Calculate Local Binary Pattern for texture analysis
        
        Args:
            gray_image: Grayscale image
        
        Returns:
            LBP image
        """
        # Simple LBP implementation
        if len(gray_image.shape) != 2:
            # If not grayscale, return empty array
            return np.array([])
        
        rows, cols = gray_image.shape
        
        if rows < 3 or cols < 3:
            # Image too small for LBP
            return np.array([])
        
        lbp = np.zeros((rows-2, cols-2), dtype=np.uint8)
        
        for i in range(1, rows-1):
            for j in range(1, cols-1):
                center = gray_image[i, j]
                code = 0
                
                # Compare with 8 neighbors
                code |= (gray_image[i-1, j-1] > center) << 7
                code |= (gray_image[i-1, j] > center) << 6
                code |= (gray_image[i-1, j+1] > center) << 5
                code |= (gray_image[i, j+1] > center) << 4
                code |= (gray_image[i+1, j+1] > center) << 3
                code |= (gray_image[i+1, j] > center) << 2
                code |= (gray_image[i+1, j-1] > center) << 1
                code |= (gray_image[i, j-1] > center) << 0
                
                lbp[i-1, j-1] = code
        
        return lbp
    
    def _calculate_entropy(self, histogram: np.ndarray) -> float:
        """
        Calculate entropy of histogram
        
        Args:
            histogram: Histogram array
        
        Returns:
            Entropy value
        """
        # Normalize histogram
        histogram = histogram.flatten()
        hist_sum = np.sum(histogram)
        
        if hist_sum == 0:
            return 0.0
        
        histogram = histogram / hist_sum
        
        # Remove zero entries to avoid log(0)
        histogram = histogram[histogram > 0]
        
        if len(histogram) == 0:
            return 0.0
        
        # Calculate entropy
        entropy = -np.sum(histogram * np.log2(histogram))
        
        return float(entropy)
