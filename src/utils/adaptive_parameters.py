"""Adaptive parameters for varying lighting conditions"""

import cv2
import numpy as np
from typing import Tuple, Dict
import logging

logger = logging.getLogger(__name__)


class AdaptiveParameterManager:
    """Manage adaptive parameters for face recognition under varying conditions"""
    
    def __init__(self):
        """Initialize adaptive parameter manager"""
        # Default parameters
        self.default_tolerance = 0.6
        self.default_confidence_threshold = 0.9
        
        # Adaptive ranges
        self.tolerance_range = (0.5, 0.7)  # (min, max)
        self.confidence_range = (0.85, 0.95)  # (min, max)
        
        # Lighting condition thresholds
        self.dark_threshold = 60
        self.bright_threshold = 180
        self.optimal_range = (80, 160)
        
        logger.info("AdaptiveParameterManager initialized")
    
    def analyze_lighting(self, frame: np.ndarray) -> Dict[str, float]:
        """
        Analyze lighting conditions in frame
        
        Args:
            frame: Frame in BGR format
        
        Returns:
            Dictionary with lighting metrics
        """
        try:
            # Convert to grayscale
            if len(frame.shape) == 3:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            else:
                gray = frame
            
            # Calculate brightness metrics
            mean_brightness = np.mean(gray)
            std_brightness = np.std(gray)
            
            # Calculate histogram
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist = hist.flatten() / hist.sum()
            
            # Calculate contrast (using histogram spread)
            contrast = np.sqrt(np.sum((np.arange(256) - mean_brightness) ** 2 * hist))
            
            # Determine lighting condition
            if mean_brightness < self.dark_threshold:
                condition = "dark"
            elif mean_brightness > self.bright_threshold:
                condition = "bright"
            elif self.optimal_range[0] <= mean_brightness <= self.optimal_range[1]:
                condition = "optimal"
            else:
                condition = "moderate"
            
            metrics = {
                'mean_brightness': mean_brightness,
                'std_brightness': std_brightness,
                'contrast': contrast,
                'condition': condition
            }
            
            logger.debug(f"Lighting analysis: {metrics}")
            return metrics
            
        except Exception as e:
            logger.error(f"Error analyzing lighting: {e}")
            return {
                'mean_brightness': 128,
                'std_brightness': 0,
                'contrast': 0,
                'condition': 'unknown'
            }
    
    def adjust_tolerance(self, lighting_metrics: Dict[str, float]) -> float:
        """
        Adjust face matching tolerance based on lighting conditions
        
        Args:
            lighting_metrics: Lighting metrics from analyze_lighting()
        
        Returns:
            Adjusted tolerance value
        """
        try:
            condition = lighting_metrics.get('condition', 'optimal')
            mean_brightness = lighting_metrics.get('mean_brightness', 128)
            contrast = lighting_metrics.get('contrast', 50)
            
            # Start with default
            tolerance = self.default_tolerance
            
            # Adjust based on lighting condition
            if condition == "dark":
                # In dark conditions, be more lenient (higher tolerance)
                # because features may be less distinct
                tolerance = self.tolerance_range[1]  # 0.7
                logger.debug("Dark lighting: increased tolerance to 0.7")
                
            elif condition == "bright":
                # In bright conditions, be more lenient (higher tolerance)
                # because of potential overexposure
                tolerance = self.tolerance_range[1]  # 0.7
                logger.debug("Bright lighting: increased tolerance to 0.7")
                
            elif condition == "optimal":
                # In optimal conditions, use stricter tolerance
                tolerance = self.tolerance_range[0]  # 0.5
                logger.debug("Optimal lighting: decreased tolerance to 0.5")
                
            else:  # moderate
                # Use default tolerance
                tolerance = self.default_tolerance  # 0.6
                logger.debug("Moderate lighting: using default tolerance 0.6")
            
            # Fine-tune based on contrast
            if contrast < 30:
                # Low contrast - be more lenient
                tolerance = min(tolerance + 0.05, self.tolerance_range[1])
                logger.debug(f"Low contrast: adjusted tolerance to {tolerance:.2f}")
            
            return tolerance
            
        except Exception as e:
            logger.error(f"Error adjusting tolerance: {e}")
            return self.default_tolerance
    
    def adjust_confidence_threshold(self, lighting_metrics: Dict[str, float]) -> float:
        """
        Adjust confidence threshold based on lighting conditions
        
        Args:
            lighting_metrics: Lighting metrics from analyze_lighting()
        
        Returns:
            Adjusted confidence threshold
        """
        try:
            condition = lighting_metrics.get('condition', 'optimal')
            
            # Start with default
            threshold = self.default_confidence_threshold
            
            # Adjust based on lighting condition
            if condition == "dark" or condition == "bright":
                # In poor lighting, lower the confidence threshold slightly
                threshold = self.confidence_range[0]  # 0.85
                logger.debug(f"{condition} lighting: lowered confidence threshold to 0.85")
                
            elif condition == "optimal":
                # In optimal conditions, use higher threshold
                threshold = self.confidence_range[1]  # 0.95
                logger.debug("Optimal lighting: raised confidence threshold to 0.95")
                
            else:  # moderate
                # Use default threshold
                threshold = self.default_confidence_threshold  # 0.9
                logger.debug("Moderate lighting: using default threshold 0.9")
            
            return threshold
            
        except Exception as e:
            logger.error(f"Error adjusting confidence threshold: {e}")
            return self.default_confidence_threshold
    
    def enhance_frame(self, frame: np.ndarray, 
                     lighting_metrics: Dict[str, float]) -> np.ndarray:
        """
        Enhance frame based on lighting conditions
        
        Args:
            frame: Frame in BGR format
            lighting_metrics: Lighting metrics from analyze_lighting()
        
        Returns:
            Enhanced frame
        """
        try:
            condition = lighting_metrics.get('condition', 'optimal')
            mean_brightness = lighting_metrics.get('mean_brightness', 128)
            
            enhanced = frame.copy()
            
            if condition == "dark":
                # Apply gamma correction to brighten
                gamma = 1.5
                inv_gamma = 1.0 / gamma
                table = np.array([((i / 255.0) ** inv_gamma) * 255 
                                 for i in np.arange(0, 256)]).astype("uint8")
                enhanced = cv2.LUT(enhanced, table)
                logger.debug("Applied gamma correction for dark lighting")
                
            elif condition == "bright":
                # Reduce brightness
                gamma = 0.7
                inv_gamma = 1.0 / gamma
                table = np.array([((i / 255.0) ** inv_gamma) * 255 
                                 for i in np.arange(0, 256)]).astype("uint8")
                enhanced = cv2.LUT(enhanced, table)
                logger.debug("Applied gamma correction for bright lighting")
            
            # Apply histogram equalization for better contrast
            if condition != "optimal":
                # Convert to YUV
                yuv = cv2.cvtColor(enhanced, cv2.COLOR_BGR2YUV)
                # Equalize Y channel
                yuv[:,:,0] = cv2.equalizeHist(yuv[:,:,0])
                # Convert back to BGR
                enhanced = cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR)
                logger.debug("Applied histogram equalization")
            
            return enhanced
            
        except Exception as e:
            logger.error(f"Error enhancing frame: {e}")
            return frame
    
    def get_adaptive_parameters(self, frame: np.ndarray) -> Dict[str, any]:
        """
        Get all adaptive parameters for current frame
        
        Args:
            frame: Frame in BGR format
        
        Returns:
            Dictionary with adaptive parameters
        """
        try:
            # Analyze lighting
            lighting_metrics = self.analyze_lighting(frame)
            
            # Get adjusted parameters
            tolerance = self.adjust_tolerance(lighting_metrics)
            confidence_threshold = self.adjust_confidence_threshold(lighting_metrics)
            
            # Enhance frame if needed
            enhanced_frame = self.enhance_frame(frame, lighting_metrics)
            
            parameters = {
                'tolerance': tolerance,
                'confidence_threshold': confidence_threshold,
                'enhanced_frame': enhanced_frame,
                'lighting_metrics': lighting_metrics
            }
            
            logger.info(f"Adaptive parameters: tolerance={tolerance:.2f}, "
                       f"confidence={confidence_threshold:.2f}, "
                       f"condition={lighting_metrics['condition']}")
            
            return parameters
            
        except Exception as e:
            logger.error(f"Error getting adaptive parameters: {e}")
            return {
                'tolerance': self.default_tolerance,
                'confidence_threshold': self.default_confidence_threshold,
                'enhanced_frame': frame,
                'lighting_metrics': {}
            }
