"""Recognition UI for real-time face recognition and attendance"""

import cv2
import numpy as np
import logging
from typing import Optional, Dict, Tuple, List
from datetime import datetime, date
import time

from src.services.recognition_service import RecognitionService
from src.utils.camera import CameraManager
from src.utils.config import config


logger = logging.getLogger(__name__)


class RecognitionUI:
    """OpenCV-based UI for real-time face recognition"""
    
    def __init__(self, recognition_service: Optional[RecognitionService] = None,
                 camera_manager: Optional[CameraManager] = None):
        """
        Initialize recognition UI
        
        Args:
            recognition_service: Recognition service instance
            camera_manager: Camera manager instance
        """
        self.recognition_service = recognition_service or RecognitionService()
        self.camera_manager = camera_manager or CameraManager()
        
        # Get configuration
        self.process_every_n_frames = config.get('recognition.process_every_n_frames', 2)
        self.window_name = "FASS - Face Recognition"
        
        # UI state
        self.is_running = False
        self.frame_count = 0
        self.last_recognition_results: List[Tuple[str, str, Tuple[int, int, int, int], bool, str]] = []
        # Format: (nis, name, location, attendance_marked, message)
        
        # Face tracking for stability
        self.enable_tracking = True  # Set to False to disable tracking completely
        self.last_face_locations: List[Tuple[int, int, int, int]] = []
        self.face_tracking_threshold = 50  # pixels - if face moves less than this, consider it same face
        self.smoothing_factor = 0.3  # 0-1, higher = smoother but slower response (reduced from 0.5)
        self.tracking_timeout = 3  # frames - clear tracking after this many frames without detection (reduced from 5)
        self.frames_without_detection = 0  # counter for tracking timeout
        
        # Duplicate attendance tracking (to show notification for a few seconds)
        self.duplicate_notifications: Dict[str, float] = {}  # nis -> timestamp
        self.notification_duration = 3.0  # seconds
        
        # Quality warning state
        self.quality_warning = None
        self.quality_warning_timestamp = 0
        
        # Colors (BGR format for OpenCV)
        self.COLOR_GREEN = (0, 255, 0)
        self.COLOR_RED = (0, 0, 255)
        self.COLOR_BLUE = (255, 0, 0)
        self.COLOR_YELLOW = (0, 255, 255)
        self.COLOR_WHITE = (255, 255, 255)
        
        logger.info("RecognitionUI initialized")
    
    def initialize(self) -> bool:
        """
        Initialize the recognition UI
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Initialize camera
            if not self.camera_manager.initialize():
                logger.error("Failed to initialize camera")
                return False
            
            # Load known face encodings
            logger.info("Loading known face encodings...")
            encodings = self.recognition_service.load_known_encodings()
            
            if not encodings:
                logger.warning("No face encodings loaded. System will run in demo mode.")
                logger.warning("Please register students first to enable recognition.")
            else:
                logger.info(f"Loaded {len(encodings)} student encodings")
            
            # Create window
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
            
            self.is_running = True
            return True
            
        except Exception as e:
            logger.error(f"Error initializing recognition UI: {e}")
            return False
    
    def _smooth_face_location(self, new_location: Tuple[int, int, int, int], 
                             old_location: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
        """
        Smooth face location to reduce jitter
        
        Args:
            new_location: Newly detected face location (x, y, w, h)
            old_location: Previous face location (x, y, w, h)
        
        Returns:
            Smoothed face location
        """
        if not old_location:
            return new_location
        
        # Apply exponential smoothing
        x_new, y_new, w_new, h_new = new_location
        x_old, y_old, w_old, h_old = old_location
        
        x = int(self.smoothing_factor * x_old + (1 - self.smoothing_factor) * x_new)
        y = int(self.smoothing_factor * y_old + (1 - self.smoothing_factor) * y_new)
        w = int(self.smoothing_factor * w_old + (1 - self.smoothing_factor) * w_new)
        h = int(self.smoothing_factor * h_old + (1 - self.smoothing_factor) * h_new)
        
        return (x, y, w, h)
    
    def _check_frame_quality(self, frame: np.ndarray) -> Optional[str]:
        """
        Check frame quality and return warning message if quality is poor
        
        Args:
            frame: Input frame in BGR format
        
        Returns:
            Warning message if quality is poor, None otherwise
        """
        try:
            # Convert to grayscale for quality checks
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Check blur (using Laplacian variance)
            blur_threshold = config.get('quality.blur_threshold', 100)
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            
            if laplacian_var < blur_threshold:
                return "WARNING: Image is blurry"
            
            # Check brightness
            brightness_range = config.get('quality.brightness_range', [50, 200])
            mean_brightness = np.mean(gray)
            
            if mean_brightness < brightness_range[0]:
                return "WARNING: Image is too dark"
            elif mean_brightness > brightness_range[1]:
                return "WARNING: Image is too bright"
            
            # Check if frame is too small
            min_dimension = min(frame.shape[0], frame.shape[1])
            if min_dimension < 480:
                return "WARNING: Frame resolution is too low"
            
            return None
            
        except Exception as e:
            logger.error(f"Error checking frame quality: {e}")
            return None
    
    def _draw_face_box(self, frame: np.ndarray, location: Tuple[int, int, int, int],
                       label: str, color: Tuple[int, int, int], 
                       show_nis: bool = True, nis: str = "") -> None:
        """
        Draw bounding box and label on frame
        
        Args:
            frame: Frame to draw on
            location: Face location as (x, y, w, h)
            label: Label text (student name)
            color: Box color in BGR format
            show_nis: Whether to show NIS
            nis: Student NIS
        """
        x, y, w, h = location
        
        # Draw rectangle
        cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
        
        # Draw label background
        label_text = label
        if show_nis and nis:
            label_text = f"{label} ({nis})"
        
        # Calculate text size
        font = cv2.FONT_HERSHEY_DUPLEX
        font_scale = 0.6
        thickness = 1
        (text_width, text_height), baseline = cv2.getTextSize(
            label_text, font, font_scale, thickness
        )
        
        # Draw background rectangle for text
        cv2.rectangle(
            frame,
            (x, y + h),
            (x + text_width + 10, y + h + text_height + baseline + 10),
            color,
            cv2.FILLED
        )
        
        # Draw text
        cv2.putText(
            frame,
            label_text,
            (x + 5, y + h + text_height + 5),
            font,
            font_scale,
            self.COLOR_WHITE,
            thickness
        )
    
    def _draw_overlay(self, frame: np.ndarray) -> None:
        """
        Draw overlay information on frame
        
        Args:
            frame: Frame to draw on
        """
        height, width = frame.shape[:2]
        
        # Draw title bar
        cv2.rectangle(frame, (0, 0), (width, 60), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            frame,
            "FASS - Face Recognition System",
            (10, 35),
            cv2.FONT_HERSHEY_DUPLEX,
            1.0,
            self.COLOR_WHITE,
            2
        )
        
        # Draw timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(
            frame,
            timestamp,
            (width - 250, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            self.COLOR_WHITE,
            1
        )
        
        # Draw no encodings warning if no students registered
        if not self.recognition_service.known_encodings:
            warning_y = 80
            cv2.rectangle(frame, (10, warning_y - 25), (width - 10, warning_y + 10), 
                         (0, 0, 200), cv2.FILLED)
            cv2.putText(
                frame,
                "NO STUDENTS REGISTERED - Please register students first (Menu 1)",
                (20, warning_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                self.COLOR_WHITE,
                2
            )
            warning_y += 50
        
        # Draw quality warning if present
        current_time = time.time()
        if self.quality_warning and (current_time - self.quality_warning_timestamp) < 5.0:
            warning_y = 80 if self.recognition_service.known_encodings else 130
            cv2.rectangle(frame, (10, warning_y - 25), (width - 10, warning_y + 10), 
                         (0, 0, 139), cv2.FILLED)
            cv2.putText(
                frame,
                self.quality_warning,
                (20, warning_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                self.COLOR_YELLOW,
                2
            )
        
        # Draw duplicate attendance notifications
        notification_y = 120
        current_time = time.time()
        expired_notifications = []
        
        for nis, timestamp in self.duplicate_notifications.items():
            if current_time - timestamp < self.notification_duration:
                student = self.recognition_service.get_student_info(nis)
                if student:
                    message = f"Attendance already recorded for {student.name} today"
                    cv2.rectangle(frame, (10, notification_y - 25), (width - 10, notification_y + 10),
                                (0, 165, 255), cv2.FILLED)
                    cv2.putText(
                        frame,
                        message,
                        (20, notification_y),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        self.COLOR_WHITE,
                        2
                    )
                    notification_y += 50
            else:
                expired_notifications.append(nis)
        
        # Remove expired notifications
        for nis in expired_notifications:
            del self.duplicate_notifications[nis]
        
        # Draw detection status
        status_y = height - 60
        num_students = len(self.recognition_service.known_encodings)
        status_text = f"Students registered: {num_students} | Faces detected: {len(self.last_recognition_results)}"
        cv2.putText(
            frame,
            status_text,
            (10, status_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            self.COLOR_WHITE,
            1
        )
        
        # Draw instructions at bottom
        instructions = "Press 'Q' to quit | Press 'R' to reload encodings"
        cv2.putText(
            frame,
            instructions,
            (10, height - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            self.COLOR_WHITE,
            1
        )
    
    def _process_frame(self, frame: np.ndarray) -> np.ndarray:
        """
        Process frame for face detection and recognition
        
        Args:
            frame: Input frame in BGR format
        
        Returns:
            Processed frame with overlays
        """
        # Check frame quality
        quality_warning = self._check_frame_quality(frame)
        if quality_warning:
            self.quality_warning = quality_warning
            self.quality_warning_timestamp = time.time()
        
        # Only process every Nth frame for performance
        should_process = (self.frame_count % self.process_every_n_frames) == 0
        
        if should_process:
            # Validate frame
            if frame is None or frame.size == 0:
                logger.warning("Invalid frame received")
                return frame
            
            # Ensure frame is in correct format (BGR, 8-bit)
            if len(frame.shape) != 3 or frame.shape[2] != 3:
                logger.error(f"Invalid frame shape: {frame.shape}")
                return frame
            
            # Ensure frame is 8-bit
            if frame.dtype != np.uint8:
                logger.warning(f"Converting frame from {frame.dtype} to uint8")
                frame = frame.astype(np.uint8)
            
            # Convert BGR to RGB for face detection (same as registration)
            try:
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            except Exception as e:
                logger.error(f"Error converting frame to RGB: {e}")
                return frame
            
            # Detect faces (using same method as registration)
            detected_faces = self.recognition_service.detect_faces(rgb_frame)
            
            # Apply smoothing to face locations for stability (if enabled)
            face_locations = []
            if detected_faces:
                # Reset timeout counter when faces are detected
                self.frames_without_detection = 0
                
                if self.enable_tracking and self.last_face_locations:
                    # Apply smoothing with previous location
                    for i, new_face in enumerate(detected_faces):
                        if i < len(self.last_face_locations):
                            # Smooth with previous location
                            smoothed_face = self._smooth_face_location(new_face, self.last_face_locations[i])
                            face_locations.append(smoothed_face)
                        else:
                            # New face, no smoothing
                            face_locations.append(new_face)
                else:
                    # No tracking or no previous locations, use raw detections
                    face_locations = detected_faces
                    
            elif self.enable_tracking and self.last_face_locations and self.frames_without_detection < self.tracking_timeout:
                # No faces detected but we had faces recently
                # Keep showing last known positions for a few frames
                self.frames_without_detection += 1
                face_locations = self.last_face_locations
                if self.frame_count % 30 == 0:
                    logger.debug(f"Frame {self.frame_count}: Using tracked face locations ({self.frames_without_detection}/{self.tracking_timeout})")
            else:
                # Timeout reached or no previous faces, clear tracking
                if self.last_face_locations:
                    logger.debug(f"Frame {self.frame_count}: Tracking timeout, clearing last positions")
                self.frames_without_detection = 0
                self.last_face_locations = []
            
            if self.frame_count % 30 == 0:  # Log every 30 frames
                logger.debug(f"Frame {self.frame_count}: Detected {len(face_locations)} face(s)")
            
            if face_locations:
                # Log face detection details
                if self.frame_count % 30 == 0:
                    for i, (x, y, w, h) in enumerate(face_locations):
                        logger.debug(f"  Face {i+1}: position=({x},{y}), size={w}x{h}")
                
                # Generate encodings for detected faces (same as registration)
                face_encodings = self.recognition_service.face_detector.generate_encodings_batch(
                    rgb_frame, face_locations
                )
                
                if self.frame_count % 30 == 0:
                    logger.debug(f"Generated {len(face_encodings)} encoding(s) from {len(face_locations)} face(s)")
                
                # Clear previous results
                self.last_recognition_results = []
                
                # Process each detected face
                for idx, (face_location, face_encoding) in enumerate(zip(face_locations, face_encodings)):
                    # Recognize face
                    nis = self.recognition_service.recognize_face(face_encoding)
                    
                    if nis:
                        # Get student info
                        student = self.recognition_service.get_student_info(nis)
                        if student:
                            # Try to mark attendance
                            success, message = self.recognition_service.mark_attendance(nis)
                            
                            if success:
                                logger.info(f"✓ Recognized and marked attendance: {student.name} (NIS: {nis})")
                            else:
                                logger.debug(f"Recognized {student.name} but attendance not marked: {message}")
                            
                            # Track duplicate notifications
                            if not success and "already recorded" in message.lower():
                                self.duplicate_notifications[nis] = time.time()
                            
                            self.last_recognition_results.append(
                                (nis, student.name, face_location, success, message)
                            )
                        else:
                            logger.warning(f"NIS {nis} recognized but student not found in database")
                            self.last_recognition_results.append(
                                (nis, "Unknown", face_location, False, "Student not found")
                            )
                    else:
                        # Unknown face
                        if self.frame_count % 30 == 0:
                            logger.debug(f"Face {idx+1} not recognized")
                        self.last_recognition_results.append(
                            ("", "Unknown", face_location, False, "Face not recognized")
                        )
            else:
                # No faces detected, clear results
                self.last_recognition_results = []
            
            # Update last known face locations for tracking
            if face_locations:
                self.last_face_locations = face_locations
        
        # Draw results on frame
        display_frame = frame.copy()
        
        # Draw all detected faces with appropriate colors
        for result in self.last_recognition_results:
            nis, name, location, attendance_marked, message = result
            
            # Choose color based on recognition status
            if name == "Unknown":
                color = self.COLOR_RED
                show_nis = False
            elif attendance_marked:
                color = self.COLOR_GREEN
                show_nis = True
            else:
                # Recognized but attendance not marked (duplicate or error)
                color = self.COLOR_YELLOW
                show_nis = True
            
            # Draw face box and label (same as registration)
            self._draw_face_box(display_frame, location, name, color, show_nis, nis)
            
            # Add detection indicator (same as registration)
            x, y, w, h = location
            # Draw small circle at top-left corner to show detection is active
            cv2.circle(display_frame, (x + 10, y + 10), 5, color, -1)
            
            # Draw tracking indicator if using smoothing
            if self.last_face_locations:
                cv2.circle(display_frame, (x + w - 10, y + 10), 3, (255, 255, 0), -1)
        
        
        # Draw overlay information
        self._draw_overlay(display_frame)
        
        return display_frame
    
    def run(self) -> None:
        """Run the recognition UI main loop"""
        if not self.is_running:
            if not self.initialize():
                logger.error("Failed to initialize recognition UI")
                return
        
        logger.info("Starting recognition UI...")
        logger.info(f"Camera initialized: {self.camera_manager.is_initialized()}")
        logger.info(f"Known encodings loaded: {len(self.recognition_service.known_encodings)} students")
        logger.info("Press 'Q' to quit, 'R' to reload encodings")
        
        try:
            frame_capture_failures = 0
            max_failures = 10
            
            while self.is_running:
                # Capture frame
                frame = self.camera_manager.capture_frame()
                
                if frame is None:
                    frame_capture_failures += 1
                    logger.warning(f"Failed to capture frame ({frame_capture_failures}/{max_failures})")
                    
                    if frame_capture_failures >= max_failures:
                        logger.error("Too many frame capture failures, stopping...")
                        break
                    
                    continue
                else:
                    frame_capture_failures = 0  # Reset counter on success
                
                # Process frame
                display_frame = self._process_frame(frame)
                
                # Display frame
                cv2.imshow(self.window_name, display_frame)
                
                # Increment frame counter
                self.frame_count += 1
                
                # Handle keyboard input
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q') or key == ord('Q'):
                    # Quit
                    logger.info("Quit requested by user")
                    break
                elif key == ord('r') or key == ord('R'):
                    # Reload encodings
                    logger.info("Reloading encodings...")
                    num_encodings = self.recognition_service.reload_encodings()
                    logger.info(f"Encodings reloaded: {len(self.recognition_service.known_encodings)} students")
        
        except KeyboardInterrupt:
            logger.info("Recognition UI interrupted by user")
        
        except Exception as e:
            logger.error(f"Error in recognition UI: {e}")
        
        finally:
            self.cleanup()
    
    def cleanup(self) -> None:
        """Cleanup resources"""
        logger.info("Cleaning up recognition UI...")
        self.is_running = False
        
        # Release camera
        self.camera_manager.release()
        
        # Destroy OpenCV windows
        cv2.destroyAllWindows()
        
        logger.info("Recognition UI cleanup complete")
    
    def stop(self) -> None:
        """Stop the recognition UI"""
        self.is_running = False


def main():
    """Main entry point for recognition UI"""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create and run UI
    ui = RecognitionUI()
    ui.run()


if __name__ == "__main__":
    main()
