"""Recognition service for face recognition workflow"""

import logging
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date, time as dt_time
import numpy as np

from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.face_utils import FaceDetector
from src.utils.liveness_detection import LivenessDetector
from src.utils.adaptive_parameters import AdaptiveParameterManager
from src.utils.config import config


logger = logging.getLogger(__name__)


class RecognitionService:
    """Service for handling face recognition and attendance recording"""
    
    def __init__(self,
                 student_repo: Optional[StudentRepository] = None,
                 attendance_repo: Optional[AttendanceRepository] = None,
                 encoding_repo: Optional[EncodingRepository] = None,
                 face_detector: Optional[FaceDetector] = None,
                 liveness_detector: Optional[LivenessDetector] = None,
                 adaptive_manager: Optional[AdaptiveParameterManager] = None):
        """
        Initialize recognition service
        
        Args:
            student_repo: Student repository instance
            attendance_repo: Attendance repository instance
            encoding_repo: Encoding repository instance
            face_detector: Face detector instance
            liveness_detector: Liveness detector instance
            adaptive_manager: Adaptive parameter manager instance
        """
        self.student_repo = student_repo or StudentRepository()
        self.attendance_repo = attendance_repo or AttendanceRepository()
        self.encoding_repo = encoding_repo or EncodingRepository()
        self.face_detector = face_detector or FaceDetector()
        self.liveness_detector = liveness_detector or LivenessDetector()
        self.adaptive_manager = adaptive_manager or AdaptiveParameterManager()
        
        # Get configuration
        self.confidence_threshold = config.get('recognition.confidence_threshold', 0.9)
        self.tolerance = config.get('recognition.tolerance', 0.6)
        self.use_liveness = config.get('recognition.use_liveness', True)
        self.use_adaptive = config.get('recognition.use_adaptive', True)
        
        # Cache for known encodings and student data
        self.known_encodings: Dict[str, List[np.ndarray]] = {}
        self.student_cache: Dict[str, Student] = {}
        
        logger.info(f"RecognitionService initialized (liveness={self.use_liveness}, adaptive={self.use_adaptive})")
    
    def load_known_encodings(self) -> Dict[str, List[np.ndarray]]:
        """
        Load all stored face encodings at startup
        
        Returns:
            Dictionary mapping NIS to list of face encodings
        """
        try:
            logger.info("Loading known face encodings...")
            
            # Load all encodings from repository
            self.known_encodings = self.encoding_repo.get_all()
            
            # Load student data into cache
            students = self.student_repo.get_all()
            self.student_cache = {student.nis: student for student in students}
            
            logger.info(f"Loaded encodings for {len(self.known_encodings)} students")
            
            return self.known_encodings
            
        except Exception as e:
            logger.error(f"Error loading known encodings: {e}")
            return {}
    
    def detect_faces(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Detect face locations in frame
        
        Args:
            frame: Image frame in RGB format
        
        Returns:
            List of face locations as (x, y, w, h) tuples
        """
        return self.face_detector.detect_faces(frame)
    
    def recognize_face(self, face_encoding: np.ndarray) -> Optional[str]:
        """
        Match face encoding against known encodings
        
        Args:
            face_encoding: Face encoding to identify
        
        Returns:
            NIS of identified student if match found, None otherwise
        """
        if not self.known_encodings:
            logger.warning("No known encodings loaded")
            return None
        
        try:
            # Prepare all known encodings for comparison
            all_known_encodings = []
            nis_list = []
            
            for nis, encodings in self.known_encodings.items():
                for encoding in encodings:
                    all_known_encodings.append(encoding)
                    nis_list.append(nis)
            
            if not all_known_encodings:
                return None
            
            # Calculate distances to all known encodings
            distances = self.face_detector.face_distance(all_known_encodings, face_encoding)
            
            # Find best match (lowest distance)
            best_match_index = np.argmin(distances)
            best_distance = distances[best_match_index]
            
            # Find second best match to check margin
            distances_sorted = np.sort(distances)
            second_best_distance = distances_sorted[1] if len(distances_sorted) > 1 else float('inf')
            
            # Calculate margin (difference between best and second best)
            margin = second_best_distance - best_distance
            
            # For OpenCV encoding with z-score normalization
            # After testing, typical distances vary significantly with:
            # - Lighting conditions
            # - Camera angle
            # - Face position
            # Same person: 10-50 (can vary widely)
            # Different people: 60-100+
            
            # Very lenient threshold for recognition (tune based on your environment)
            distance_threshold = 60.0  # Very lenient for testing
            min_margin = 1.0  # Very flexible
            
            logger.debug(f"Best match: distance={best_distance:.2f}, margin={margin:.2f}, threshold={distance_threshold}")
            
            # Check if distance is good
            if best_distance < distance_threshold:
                # If margin is good, accept immediately
                if margin >= min_margin:
                    identified_nis = nis_list[best_match_index]
                    logger.info(f"✓ Face recognized as {identified_nis} (distance={best_distance:.2f}, margin={margin:.2f})")
                    return identified_nis
                # If distance is very good (< 40), accept even with small margin
                elif best_distance < 40.0:
                    identified_nis = nis_list[best_match_index]
                    logger.info(f"✓ Face recognized as {identified_nis} (distance={best_distance:.2f}, very good match)")
                    return identified_nis
                else:
                    logger.debug(f"Ambiguous match: margin {margin:.2f} too small (need >= {min_margin})")
                    return None
            else:
                logger.debug(f"No match: distance {best_distance:.2f} too large (need < {distance_threshold})")
                return None
                
        except Exception as e:
            logger.error(f"Error recognizing face: {e}", exc_info=True)
            return None
    
    def is_duplicate_attendance(self, nis: str, target_date: Optional[date] = None) -> bool:
        """
        Check if attendance already recorded for student on date
        
        Args:
            nis: Student identification number
            target_date: Date to check (uses today if None)
        
        Returns:
            True if attendance already recorded, False otherwise
        """
        if target_date is None:
            target_date = date.today()
        
        try:
            return self.attendance_repo.exists(nis, target_date)
            
        except Exception as e:
            logger.error(f"Error checking duplicate attendance: {e}")
            return False
    
    def mark_attendance(self, nis: str) -> Tuple[bool, str]:
        """
        Record attendance for identified student
        
        Args:
            nis: Student identification number
        
        Returns:
            Tuple of (success, message)
        """
        try:
            # Check if student exists in cache
            if nis not in self.student_cache:
                # Try to load from database
                student = self.student_repo.get_by_nis(nis)
                if student is None:
                    return False, f"Student {nis} not found in database"
                self.student_cache[nis] = student
            
            student = self.student_cache[nis]
            
            # Check for duplicate attendance
            today = date.today()
            if self.is_duplicate_attendance(nis, today):
                logger.info(f"Duplicate attendance attempt for {nis} on {today}")
                return False, f"Attendance already recorded for {student.name} today"
            
            # Create attendance record
            now = datetime.now()
            attendance = Attendance(
                nis=nis,
                student_name=student.name,
                class_name=student.class_name,
                date=today,
                time=now.time(),
                status="Present"
            )
            
            # Save to database
            attendance_id = self.attendance_repo.create(attendance)
            
            if attendance_id:
                logger.info(f"Attendance recorded for {student.name} (NIS: {nis})")
                return True, f"Attendance recorded for {student.name}"
            else:
                return False, "Failed to save attendance record"
                
        except ValueError as e:
            # Duplicate attendance error from repository
            logger.warning(f"Duplicate attendance: {e}")
            return False, str(e)
        
        except Exception as e:
            logger.error(f"Error marking attendance: {e}")
            return False, f"Error recording attendance: {e}"
    
    def check_liveness(self, frame: np.ndarray, 
                      face_location: Tuple[int, int, int, int]) -> Tuple[bool, dict]:
        """
        Check if detected face is from a live person
        
        Args:
            frame: Frame in BGR format
            face_location: Face location as (x, y, w, h)
        
        Returns:
            Tuple of (is_live, scores_dict)
        """
        if not self.use_liveness:
            return True, {}
        
        try:
            is_live, scores = self.liveness_detector.detect_liveness(frame, face_location)
            return is_live, scores
        except Exception as e:
            logger.error(f"Error in liveness check: {e}")
            return False, {}
    
    def process_frame(self, frame: np.ndarray) -> List[Tuple[str, Tuple[int, int, int, int], bool, dict]]:
        """
        Process a frame to detect and recognize faces, and mark attendance
        
        Args:
            frame: Image frame in RGB format
        
        Returns:
            List of tuples: (student_name, face_location, attendance_marked, info_dict)
            student_name is "Unknown" for unrecognized faces
            info_dict contains additional information like liveness status
        """
        results = []
        
        try:
            # Get adaptive parameters if enabled
            if self.use_adaptive:
                adaptive_params = self.adaptive_manager.get_adaptive_parameters(frame)
                enhanced_frame = adaptive_params['enhanced_frame']
                # Update tolerance and confidence threshold
                self.tolerance = adaptive_params['tolerance']
                self.confidence_threshold = adaptive_params['confidence_threshold']
                logger.debug(f"Using adaptive parameters: tolerance={self.tolerance:.2f}, "
                           f"confidence={self.confidence_threshold:.2f}")
            else:
                enhanced_frame = frame
            
            # Detect faces in frame
            face_locations = self.detect_faces(enhanced_frame)
            
            if not face_locations:
                return results
            
            # Generate encodings for detected faces
            face_encodings = self.face_detector.generate_encodings_batch(enhanced_frame, face_locations)
            
            # Match each face
            for face_location, face_encoding in zip(face_locations, face_encodings):
                info = {'liveness': None, 'liveness_scores': {}}
                
                # Check liveness if enabled
                if self.use_liveness:
                    is_live, liveness_scores = self.check_liveness(frame, face_location)
                    info['liveness'] = is_live
                    info['liveness_scores'] = liveness_scores
                    
                    if not is_live:
                        logger.warning("Liveness check failed - possible spoofing attempt")
                        results.append(("Spoofing Detected", face_location, False, info))
                        continue
                
                # Recognize face
                nis = self.recognize_face(face_encoding)
                
                if nis:
                    student = self.student_cache.get(nis)
                    student_name = student.name if student else "Unknown"
                    
                    # Try to mark attendance
                    success, _ = self.mark_attendance(nis)
                    results.append((student_name, face_location, success, info))
                else:
                    results.append(("Unknown", face_location, False, info))
            
            return results
            
        except Exception as e:
            logger.error(f"Error processing frame: {e}")
            return results
    
    def get_student_info(self, nis: str) -> Optional[Student]:
        """
        Get student information from cache or database
        
        Args:
            nis: Student identification number
        
        Returns:
            Student object if found, None otherwise
        """
        # Check cache first
        if nis in self.student_cache:
            return self.student_cache[nis]
        
        # Load from database
        try:
            student = self.student_repo.get_by_nis(nis)
            if student:
                self.student_cache[nis] = student
            return student
        except Exception as e:
            logger.error(f"Error getting student info: {e}")
            return None
    
    def reload_encodings(self) -> bool:
        """
        Reload encodings from storage (useful after new registrations)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self.load_known_encodings()
            return True
        except Exception as e:
            logger.error(f"Error reloading encodings: {e}")
            return False
