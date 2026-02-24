# Testing & Development Tools

This folder contains testing and debugging tools for development and troubleshooting.

## Test Scripts

### Face Detection Tests
- `test_camera_detection.py` - Test camera and face detection with live preview
- `quick_test_detection.py` - Quick 5-second detection test
- `QUICK_TEST_DETECTION.bat` - Batch wrapper for quick test

### Face Recognition Tests
- `test_recognition_simple.py` - Simple recognition test
- `test_recognition_debug.py` - Detailed recognition debugging
- `TEST_RECOGNITION_NOW.bat` - Batch wrapper for recognition test

### Component Tests
- `test_camera.py` - Camera functionality test
- `test_encoding*.py` - Encoding generation tests
- `test_face_detection*.py` - Face detection tests
- `test_mediapipe.py` - MediaPipe integration test

### Debug Tools
- `debug_*.py` - Various debugging scripts
- `debug_*.bat` - Batch wrappers for debug scripts

## Quick Start Tools

Numbered batch files for quick workflow:
- `1_RESET_ENCODINGS.bat` - Reset all face encodings
- `2_REGISTER_STUDENTS.bat` - Launch student registration
- `3_TEST_RECOGNITION.bat` - Test recognition system
- `4_CHECK_STUDENTS.bat` - Check registered students
- `5_TEST_RECOGNITION_DEBUG.bat` - Debug recognition issues

## Usage

### Quick Test
```cmd
QUICK_TEST_DETECTION.bat
```

### Full Test with Preview
```cmd
TEST_DETECTION_NOW.bat
```

### Recognition Test
```cmd
TEST_RECOGNITION_NOW.bat
```

## For Developers

These tools are primarily for:
- Testing new features
- Debugging issues
- Validating system components
- Performance testing

Regular users should use the main application (`main.py`) instead.
