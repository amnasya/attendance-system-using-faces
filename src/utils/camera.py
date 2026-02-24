"""Camera utilities for FASS"""

import cv2
import numpy as np
from typing import Optional, Tuple
import logging
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    from src.utils.config import config
except ImportError:
    # Fallback for when imported dynamically
    import importlib.util
    config_path = Path(__file__).parent / "config.py"
    spec = importlib.util.spec_from_file_location("config", config_path)
    config_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(config_module)
    config = config_module.config


logger = logging.getLogger(__name__)


class CameraManager:
    """Manages camera initialization and frame capture"""
    
    def __init__(self, device_id: Optional[int] = None, 
                 resolution: Optional[Tuple[int, int]] = None,
                 fps: Optional[int] = None):
        """
        Initialize camera manager
        
        Args:
            device_id: Camera device ID (default from config)
            resolution: Camera resolution as (width, height) (default from config)
            fps: Frames per second (default from config)
        """
        self.device_id = device_id if device_id is not None else config.get('camera.device_id', 0)
        
        # Get resolution from config if not provided
        if resolution is None:
            res_list = config.get('camera.resolution', [1280, 720])
            self.resolution = tuple(res_list)
        else:
            self.resolution = resolution
        
        self.fps = fps if fps is not None else config.get('camera.fps', 30)
        self.camera: Optional[cv2.VideoCapture] = None
        self._is_initialized = False
    
    def initialize(self) -> bool:
        """
        Initialize the camera
        
        Returns:
            True if camera initialized successfully, False otherwise
        """
        try:
            logger.info(f"Initializing camera with device_id={self.device_id}")
            self.camera = cv2.VideoCapture(self.device_id)
            
            if not self.camera.isOpened():
                logger.error(f"Failed to open camera with device_id={self.device_id}")
                return False
            
            # Set camera properties
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self.camera.set(cv2.CAP_PROP_FPS, self.fps)
            
            # Verify settings
            actual_width = int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = int(self.camera.get(cv2.CAP_PROP_FPS))
            
            logger.info(f"Camera initialized: {actual_width}x{actual_height} @ {actual_fps}fps")
            
            self._is_initialized = True
            return True
            
        except Exception as e:
            logger.error(f"Error initializing camera: {e}")
            return False
    
    def capture_frame(self) -> Optional[np.ndarray]:
        """
        Capture a single frame from the camera
        
        Returns:
            Frame as numpy array (BGR format) or None if capture failed
        """
        if not self._is_initialized or self.camera is None:
            logger.error("Camera not initialized. Call initialize() first.")
            return None
        
        try:
            ret, frame = self.camera.read()
            
            if not ret or frame is None:
                logger.warning("Failed to capture frame from camera")
                return None
            
            return frame
            
        except Exception as e:
            logger.error(f"Error capturing frame: {e}")
            return None
    
    def preprocess_frame(self, frame: np.ndarray, 
                        target_size: Optional[Tuple[int, int]] = None,
                        convert_to_rgb: bool = True) -> np.ndarray:
        """
        Preprocess frame for face detection
        
        Args:
            frame: Input frame in BGR format
            target_size: Target size as (width, height). If None, no resizing
            convert_to_rgb: Whether to convert BGR to RGB
        
        Returns:
            Preprocessed frame
        """
        processed = frame.copy()
        
        # Resize if target size specified
        if target_size is not None:
            processed = cv2.resize(processed, target_size)
        
        # Convert BGR to RGB if requested (face_recognition library expects RGB)
        if convert_to_rgb:
            processed = cv2.cvtColor(processed, cv2.COLOR_BGR2RGB)
        
        return processed
    
    def is_initialized(self) -> bool:
        """Check if camera is initialized"""
        return self._is_initialized
    
    def release(self) -> None:
        """Release camera resources"""
        if self.camera is not None:
            logger.info("Releasing camera")
            self.camera.release()
            self._is_initialized = False
    
    def __enter__(self):
        """Context manager entry"""
        self.initialize()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.release()
    
    def __del__(self):
        """Destructor to ensure camera is released"""
        self.release()
