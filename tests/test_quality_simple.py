"""Simple test to debug quality warning"""

import numpy as np
from unittest.mock import Mock, patch, MagicMock
import sys


# Mock cv2 before importing
if 'cv2' not in sys.modules:
    cv2_mock = MagicMock()
    # Mock cv2.cvtColor to return grayscale
    def mock_cvtColor(img, code):
        if len(img.shape) == 3:
            # Convert to grayscale by averaging channels
            return np.mean(img, axis=2).astype(np.uint8)
        return img
    
    # Mock cv2.Laplacian to return an array
    def mock_Laplacian(img, dtype):
        # Return a simple edge detection result
        result = np.zeros_like(img, dtype=np.float64)
        result[1:-1, 1:-1] = 4 * img[1:-1, 1:-1] - img[:-2, 1:-1] - img[2:, 1:-1] - img[1:-1, :-2] - img[1:-1, 2:]
        return result
    
    cv2_mock.cvtColor = mock_cvtColor
    cv2_mock.Laplacian = mock_Laplacian
    cv2_mock.COLOR_BGR2GRAY = 6
    cv2_mock.CV_64F = 6
    sys.modules['cv2'] = cv2_mock


from src.ui.recognition_ui import RecognitionUI
from src.services.recognition_service import RecognitionService
from src.utils.camera import CameraManager


def mock_config_get(key, default=None):
    """Mock config.get to return actual values"""
    config_values = {
        'quality.blur_threshold': 100,
        'quality.brightness_range': [50, 200],
        'quality.min_face_size': 100,
        'recognition.process_every_n_frames': 2,
    }
    return config_values.get(key, default)


@patch('src.ui.recognition_ui.config.get', side_effect=mock_config_get)
def test_dark_frame_warning(mock_cfg):
    """Test that dark frames trigger a warning"""
    # Create mock services
    recognition_service = Mock(spec=RecognitionService)
    camera_manager = Mock(spec=CameraManager)
    
    # Create recognition UI
    ui = RecognitionUI(
        recognition_service=recognition_service,
        camera_manager=camera_manager
    )
    
    # Create a dark frame (brightness = 0)
    frame = np.full((480, 640, 3), 0, dtype=np.uint8)
    
    # Check frame quality
    warning = ui._check_frame_quality(frame)
    
    print(f"Warning: {warning}")
    
    # Should return a warning for dark frames
    assert warning is not None, "Expected warning for dark frame"
    assert "dark" in warning.lower() or "brightness" in warning.lower()


if __name__ == "__main__":
    test_dark_frame_warning()
    print("Test passed!")
