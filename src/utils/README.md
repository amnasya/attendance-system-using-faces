# Camera Utilities and Face Detection

This module provides camera management and face detection utilities for the Face Attendance System.

## Components

### 1. Config (`config.py`)

Configuration loader that reads from `config.yaml`.

**Usage:**
```python
from src.utils import config

# Get specific config value
device_id = config.get('camera.device_id')

# Get entire section
camera_config = config.camera
recognition_config = config.recognition
```

### 2. CameraManager (`camera.py`)

Manages camera initialization, frame capture, and preprocessing.

**Features:**
- Camera initialization with configurable device ID, resolution, and FPS
- Frame capture from camera
- Frame preprocessing (resize, BGR to RGB conversion)
- Context manager support for automatic resource cleanup
- Error handling and logging

**Usage:**
```python
from src.utils import CameraManager

# Using context manager (recommended)
with CameraManager() as camera:
    frame = camera.capture_frame()
    if frame is not None:
        # Process frame
        rgb_frame = camera.preprocess_frame(frame, convert_to_rgb=True)

# Manual management
camera = CameraManager(device_id=0, resolution=(1280, 720))
if camera.initialize():
    frame = camera.capture_frame()
    camera.release()
```

**Requirements Satisfied:**
- Requirement 2.1: Continuously monitor camera feed for faces
- Requirement 2.2: Detect faces within 1 second
- Requirement 6.5: Support 720p resolution

### 3. FaceDetector (`face_utils.py`)

Face detection and encoding generation using the face_recognition library.

**Features:**
- Configurable detection model (HOG for CPU, CNN for GPU)
- Single and batch face detection
- Face encoding generation
- Face comparison and distance calculation
- Visual overlay drawing (bounding boxes and labels)

**Usage:**
```python
from src.utils import FaceDetector
import cv2

# Initialize detector
detector = FaceDetector(model='hog')  # or 'cnn' for GPU

# Detect faces in image (RGB format)
face_locations = detector.detect_faces(rgb_image)

# Generate encoding for a face
encoding = detector.generate_encoding(rgb_image, face_location)

# Generate encodings for multiple faces
encodings = detector.generate_encodings_batch(rgb_image, face_locations)

# Compare faces
matches = detector.compare_faces(known_encodings, test_encoding)
distances = detector.face_distance(known_encodings, test_encoding)

# Draw bounding box on image (BGR format for display)
detector.draw_face_box(bgr_image, face_location, label="John Doe", color=(0, 255, 0))
```

**Requirements Satisfied:**
- Requirement 2.1: Continuously monitor camera feed
- Requirement 2.2: Detect faces within 1 second
- Requirement 2.3: Compare detected faces against stored encodings

### 4. QualityChecker (`face_utils.py`)

Image quality validation for face recognition.

**Features:**
- Face size validation
- Blur detection using Laplacian variance
- Brightness validation
- Comprehensive quality check with detailed feedback

**Usage:**
```python
from src.utils import QualityChecker

checker = QualityChecker()

# Check individual quality metrics
is_large_enough = checker.check_face_size(face_location)
is_sharp = checker.check_blur(image, face_location)
is_well_lit = checker.check_brightness(image, face_location)

# Comprehensive quality check
is_good, reason = checker.check_quality(image, face_location)
if not is_good:
    print(f"Quality issue: {reason}")
```

**Requirements Satisfied:**
- Requirement 6.5: Achieve accuracy with 720p resolution
- Requirement 8.4: Display warning when quality degrades

## Configuration

All components use configuration from `config.yaml`:

```yaml
camera:
  device_id: 0
  resolution: [1280, 720]
  fps: 30

recognition:
  model: "hog"  # or "cnn"
  tolerance: 0.6
  num_jitters: 1

quality:
  min_face_size: 100
  blur_threshold: 100
  brightness_range: [50, 200]
```

## Error Handling

All components include comprehensive error handling:
- Camera initialization failures
- Frame capture errors
- Face detection failures
- Invalid configuration values

Errors are logged using Python's logging module.

## Performance Considerations

- **HOG model**: Faster, suitable for CPU-only systems
- **CNN model**: More accurate, requires GPU for real-time performance
- Frame preprocessing can resize images to reduce processing time
- Batch encoding generation is more efficient than individual calls

## Dependencies

- `opencv-python`: Camera interface and image processing
- `face_recognition`: Face detection and encoding
- `numpy`: Array operations
- `PyYAML`: Configuration loading

## Testing

Run the test script to verify functionality:
```bash
python test_camera_utils.py
```

Note: Camera tests require physical camera hardware and may need to be run manually.
