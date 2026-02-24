"""Unit tests for camera utilities"""

import pytest
import numpy as np
import cv2
from unittest.mock import Mock, patch, MagicMock
import sys

# Mock face_recognition before importing anything from src
sys.modules['face_recognition'] = Mock()

from src.utils.camera import CameraManager


class TestCameraManagerInitialization:
    """Test camera initialization with valid and invalid device IDs"""
    
    def test_init_with_default_device_id(self):
        """Test initialization with default device ID from config"""
        camera = CameraManager()
        assert camera.device_id == 0  # Default from config
        assert camera.resolution == (1280, 720)
        assert camera.fps == 30
        assert not camera.is_initialized()
    
    def test_init_with_custom_device_id(self):
        """Test initialization with custom device ID"""
        camera = CameraManager(device_id=1)
        assert camera.device_id == 1
        assert not camera.is_initialized()
    
    def test_init_with_custom_resolution(self):
        """Test initialization with custom resolution"""
        camera = CameraManager(resolution=(640, 480))
        assert camera.resolution == (640, 480)
    
    def test_init_with_custom_fps(self):
        """Test initialization with custom FPS"""
        camera = CameraManager(fps=60)
        assert camera.fps == 60
    
    @patch('cv2.VideoCapture')
    def test_initialize_with_valid_device(self, mock_video_capture):
        """Test successful camera initialization with valid device ID"""
        # Setup mock
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager(device_id=0)
        result = camera.initialize()
        
        assert result is True
        assert camera.is_initialized()
        mock_video_capture.assert_called_once_with(0)
        mock_camera.set.assert_any_call(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        mock_camera.set.assert_any_call(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        mock_camera.set.assert_any_call(cv2.CAP_PROP_FPS, 30)
    
    @patch('cv2.VideoCapture')
    def test_initialize_with_invalid_device(self, mock_video_capture):
        """Test camera initialization failure with invalid device ID"""
        # Setup mock to simulate camera not opening
        mock_camera = Mock()
        mock_camera.isOpened.return_value = False
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager(device_id=999)
        result = camera.initialize()
        
        assert result is False
        assert not camera.is_initialized()
    
    @patch('cv2.VideoCapture')
    def test_initialize_with_exception(self, mock_video_capture):
        """Test camera initialization handles exceptions gracefully"""
        # Setup mock to raise exception
        mock_video_capture.side_effect = Exception("Camera error")
        
        camera = CameraManager(device_id=0)
        result = camera.initialize()
        
        assert result is False
        assert not camera.is_initialized()


class TestCameraFrameCapture:
    """Test frame capture and preprocessing"""
    
    @patch('cv2.VideoCapture')
    def test_capture_frame_success(self, mock_video_capture):
        """Test successful frame capture"""
        # Create a dummy frame
        dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        # Setup mock
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (True, dummy_frame)
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        frame = camera.capture_frame()
        
        assert frame is not None
        assert isinstance(frame, np.ndarray)
        assert frame.shape == (720, 1280, 3)
    
    @patch('cv2.VideoCapture')
    def test_capture_frame_without_initialization(self, mock_video_capture):
        """Test frame capture fails when camera not initialized"""
        camera = CameraManager()
        frame = camera.capture_frame()
        
        assert frame is None
    
    @patch('cv2.VideoCapture')
    def test_capture_frame_read_failure(self, mock_video_capture):
        """Test frame capture handles read failure"""
        # Setup mock to simulate read failure
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.return_value = (False, None)
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        frame = camera.capture_frame()
        
        assert frame is None
    
    @patch('cv2.VideoCapture')
    def test_capture_frame_exception(self, mock_video_capture):
        """Test frame capture handles exceptions"""
        # Setup mock to raise exception on read
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.read.side_effect = Exception("Read error")
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        frame = camera.capture_frame()
        
        assert frame is None


class TestFramePreprocessing:
    """Test frame preprocessing functionality"""
    
    def test_preprocess_frame_no_changes(self):
        """Test preprocessing with no modifications"""
        camera = CameraManager()
        original_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Don't resize, don't convert color
        processed = camera.preprocess_frame(original_frame, target_size=None, convert_to_rgb=False)
        
        assert processed.shape == original_frame.shape
        # Verify it's a copy by checking it's not the same object
        assert processed is not original_frame
    
    def test_preprocess_frame_resize(self):
        """Test frame resizing"""
        camera = CameraManager()
        original_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        
        processed = camera.preprocess_frame(original_frame, target_size=(640, 480), convert_to_rgb=False)
        
        assert processed.shape == (480, 640, 3)
    
    def test_preprocess_frame_bgr_to_rgb(self):
        """Test BGR to RGB conversion"""
        camera = CameraManager()
        # Create a frame with distinct BGR values
        bgr_frame = np.zeros((100, 100, 3), dtype=np.uint8)
        bgr_frame[:, :, 0] = 255  # Blue channel
        bgr_frame[:, :, 1] = 128  # Green channel
        bgr_frame[:, :, 2] = 64   # Red channel
        
        rgb_frame = camera.preprocess_frame(bgr_frame, target_size=None, convert_to_rgb=True)
        
        # After conversion, channels should be swapped
        assert rgb_frame[0, 0, 0] == 64   # Red (was BGR[2])
        assert rgb_frame[0, 0, 1] == 128  # Green (was BGR[1])
        assert rgb_frame[0, 0, 2] == 255  # Blue (was BGR[0])
    
    def test_preprocess_frame_resize_and_convert(self):
        """Test both resizing and color conversion"""
        camera = CameraManager()
        original_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        original_frame[:, :, 0] = 255  # Blue channel
        
        processed = camera.preprocess_frame(original_frame, target_size=(320, 240), convert_to_rgb=True)
        
        assert processed.shape == (240, 320, 3)
        # Blue should now be in the last channel (RGB format)
        assert processed[0, 0, 2] == 255


class TestCameraResourceManagement:
    """Test camera resource management and cleanup"""
    
    @patch('cv2.VideoCapture')
    def test_release_camera(self, mock_video_capture):
        """Test camera release"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        assert camera.is_initialized()
        
        camera.release()
        
        mock_camera.release.assert_called_once()
        assert not camera.is_initialized()
    
    @patch('cv2.VideoCapture')
    def test_context_manager(self, mock_video_capture):
        """Test camera as context manager"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        with CameraManager() as camera:
            assert camera.is_initialized()
        
        # Camera should be released after exiting context
        mock_camera.release.assert_called()
    
    @patch('cv2.VideoCapture')
    def test_release_without_initialization(self, mock_video_capture):
        """Test release without initialization doesn't crash"""
        camera = CameraManager()
        camera.release()  # Should not raise exception
        
        assert not camera.is_initialized()


class TestCameraErrorHandling:
    """Test error handling for camera failures"""
    
    @patch('cv2.VideoCapture')
    def test_multiple_initialization_attempts(self, mock_video_capture):
        """Test multiple initialization attempts"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        
        # First initialization
        result1 = camera.initialize()
        assert result1 is True
        
        # Second initialization (should work)
        result2 = camera.initialize()
        assert result2 is True
    
    @patch('cv2.VideoCapture')
    def test_capture_after_release(self, mock_video_capture):
        """Test frame capture after camera release"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        camera.release()
        
        # Attempt to capture after release
        frame = camera.capture_frame()
        assert frame is None
    
    @patch('cv2.VideoCapture')
    def test_camera_disconnection_during_capture(self, mock_video_capture):
        """Test handling of camera disconnection during capture"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        
        # First read succeeds, second fails (simulating disconnection)
        dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        mock_camera.read.side_effect = [(True, dummy_frame), (False, None)]
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        
        # First capture succeeds
        frame1 = camera.capture_frame()
        assert frame1 is not None
        
        # Second capture fails (camera disconnected)
        frame2 = camera.capture_frame()
        assert frame2 is None
