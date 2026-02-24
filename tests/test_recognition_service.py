"""Unit tests for recognition service"""
import pytest
import numpy as np
from datetime import date, datetime, time as dt_time
from unittest.mock import Mock, MagicMock, patch
import tempfile
import os

from src.services.recognition_service import RecognitionService
from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.face_utils import FaceDetector


class TestRecognitionService:
    """Test suite for RecognitionService"""
    
    @pytest.fixture
    def mock_repos(self):
        """Create mock repositories"""
        student_repo = Mock(spec=StudentRepository)
        attendance_repo = Mock(spec=AttendanceRepository)
        encoding_repo = Mock(spec=EncodingRepository)
        face_detector = Mock(spec=FaceDetector)
        
        return {
            'student_repo': student_repo,
            'attendance_repo': attendance_repo,
            'encoding_repo': encoding_repo,
            'face_detector': face_detector
        }
    
    @pytest.fixture
    def sample_students(self):
        """Create sample student data"""
        return [
            Student(nis="12345", name="John Doe", class_name="10A", num_encodings=5),
            Student(nis="67890", name="Jane Smith", class_name="10B", num_encodings=5)
        ]
    
    @pytest.fixture
    def sample_encodings(self):
        """Create sample face encodings"""
        # Create dummy encodings (128-dimensional vectors)
        return {
            "12345": [np.random.rand(128) for _ in range(5)],
            "67890": [np.random.rand(128) for _ in range(5)]
        }
    
    def test_initialization(self, mock_repos):
        """Test service initialization"""
        service = RecognitionService(
            student_repo=mock_repos['student_repo'],
            attendance_repo=mock_repos['attendance_repo'],
            encoding_repo=mock_repos['encoding_repo'],
            face_detector=mock_repos['face_detector']
        )
        
        assert service.student_repo == mock_repos['student_repo']
        assert service.attendance_repo == mock_repos['attendance_repo']
        assert service.encoding_repo == mock_repos['encoding_repo']
        assert service.face_detector == mock_repos['face_detector']
        assert isinstance(service.known_encodings, dict)
        assert isinstance(service.student_cache, dict)
    
    def test_load_known_encodings(self, mock_repos, sample_students, sample_encodings):
        """Test loading known encodings"""
        mock_repos['encoding_repo'].get_all.return_value = sample_encodings
        mock_repos['student_repo'].get_all.return_value = sample_students
        
        service = RecognitionService(**mock_repos)
        result = service.load_known_encodings()
        
        assert result == sample_encodings
        assert service.known_encodings == sample_encodings
        assert len(service.student_cache) == 2
        assert "12345" in service.student_cache
        assert "67890" in service.student_cache
        
        mock_repos['encoding_repo'].get_all.assert_called_once()
        mock_repos['student_repo'].get_all.assert_called_once()
    
    def test_detect_faces(self, mock_repos):
        """Test face detection"""
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        expected_locations = [(100, 200, 300, 150)]
        
        mock_repos['face_detector'].detect_faces.return_value = expected_locations
        
        service = RecognitionService(**mock_repos)
        result = service.detect_faces(mock_frame)
        
        assert result == expected_locations
        mock_repos['face_detector'].detect_faces.assert_called_once_with(mock_frame)
    
    def test_recognize_face_with_match(self, mock_repos, sample_encodings):
        """Test face recognition with successful match"""
        service = RecognitionService(**mock_repos)
        service.known_encodings = sample_encodings
        
        # Create a test encoding
        test_encoding = np.random.rand(128)
        
        # Mock face_distance to return low distance (good match) for first student
        mock_repos['face_detector'].face_distance.return_value = np.array([0.05, 0.08, 0.06, 0.07, 0.09])
        
        result = service.recognize_face(test_encoding)
        
        # Should recognize the student with best match
        assert result is not None
        assert result in sample_encodings.keys()
    
    def test_recognize_face_no_match(self, mock_repos, sample_encodings):
        """Test face recognition with no match (low confidence)"""
        service = RecognitionService(**mock_repos)
        service.known_encodings = sample_encodings
        
        # Create a test encoding
        test_encoding = np.random.rand(128)
        
        # Mock face_distance to return high distances (poor matches)
        mock_repos['face_detector'].face_distance.return_value = np.array([0.8, 0.85, 0.9, 0.88, 0.92])
        
        result = service.recognize_face(test_encoding)
        
        # Should not recognize (confidence too low)
        assert result is None
    
    def test_recognize_face_empty_encodings(self, mock_repos):
        """Test face recognition with no known encodings"""
        service = RecognitionService(**mock_repos)
        service.known_encodings = {}
        
        test_encoding = np.random.rand(128)
        result = service.recognize_face(test_encoding)
        
        assert result is None
    
    def test_is_duplicate_attendance_true(self, mock_repos):
        """Test duplicate attendance detection when attendance exists"""
        mock_repos['attendance_repo'].exists.return_value = True
        
        service = RecognitionService(**mock_repos)
        result = service.is_duplicate_attendance("12345", date.today())
        
        assert result is True
        mock_repos['attendance_repo'].exists.assert_called_once_with("12345", date.today())
    
    def test_is_duplicate_attendance_false(self, mock_repos):
        """Test duplicate attendance detection when attendance doesn't exist"""
        mock_repos['attendance_repo'].exists.return_value = False
        
        service = RecognitionService(**mock_repos)
        result = service.is_duplicate_attendance("12345", date.today())
        
        assert result is False
        mock_repos['attendance_repo'].exists.assert_called_once_with("12345", date.today())
    
    def test_mark_attendance_success(self, mock_repos, sample_students):
        """Test successful attendance marking"""
        student = sample_students[0]
        mock_repos['attendance_repo'].exists.return_value = False
        mock_repos['attendance_repo'].create.return_value = 1
        
        service = RecognitionService(**mock_repos)
        service.student_cache = {student.nis: student}
        
        success, message = service.mark_attendance(student.nis)
        
        assert success is True
        assert student.name in message
        mock_repos['attendance_repo'].create.assert_called_once()
    
    def test_mark_attendance_duplicate(self, mock_repos, sample_students):
        """Test attendance marking with duplicate"""
        student = sample_students[0]
        mock_repos['attendance_repo'].exists.return_value = True
        
        service = RecognitionService(**mock_repos)
        service.student_cache = {student.nis: student}
        
        success, message = service.mark_attendance(student.nis)
        
        assert success is False
        assert "already recorded" in message.lower()
        mock_repos['attendance_repo'].create.assert_not_called()
    
    def test_mark_attendance_student_not_found(self, mock_repos):
        """Test attendance marking when student not found"""
        mock_repos['student_repo'].get_by_nis.return_value = None
        
        service = RecognitionService(**mock_repos)
        success, message = service.mark_attendance("99999")
        
        assert success is False
        assert "not found" in message.lower()
        mock_repos['attendance_repo'].create.assert_not_called()
    
    def test_mark_attendance_database_error(self, mock_repos, sample_students):
        """Test attendance marking with database error"""
        student = sample_students[0]
        mock_repos['attendance_repo'].exists.return_value = False
        mock_repos['attendance_repo'].create.side_effect = Exception("Database error")
        
        service = RecognitionService(**mock_repos)
        service.student_cache = {student.nis: student}
        
        success, message = service.mark_attendance(student.nis)
        
        assert success is False
        assert "error" in message.lower()
    
    def test_process_frame_with_known_face(self, mock_repos, sample_students, sample_encodings):
        """Test frame processing with known face"""
        student = sample_students[0]
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        face_location = (100, 200, 300, 150)
        test_encoding = np.random.rand(128)
        
        # Setup mocks
        mock_repos['face_detector'].detect_faces.return_value = [face_location]
        mock_repos['face_detector'].generate_encodings_batch.return_value = [test_encoding]
        mock_repos['face_detector'].face_distance.return_value = np.array([0.05, 0.08, 0.06, 0.07, 0.09])
        mock_repos['attendance_repo'].exists.return_value = False
        mock_repos['attendance_repo'].create.return_value = 1
        
        service = RecognitionService(**mock_repos)
        service.known_encodings = sample_encodings
        service.student_cache = {student.nis: student}
        
        results = service.process_frame(mock_frame)
        
        assert len(results) == 1
        name, location, marked = results[0]
        assert name == student.name
        assert location == face_location
        assert marked is True
    
    def test_process_frame_with_unknown_face(self, mock_repos, sample_encodings):
        """Test frame processing with unknown face"""
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        face_location = (100, 200, 300, 150)
        test_encoding = np.random.rand(128)
        
        # Setup mocks - high distances (no match)
        mock_repos['face_detector'].detect_faces.return_value = [face_location]
        mock_repos['face_detector'].generate_encodings_batch.return_value = [test_encoding]
        mock_repos['face_detector'].face_distance.return_value = np.array([0.8, 0.85, 0.9, 0.88, 0.92])
        
        service = RecognitionService(**mock_repos)
        service.known_encodings = sample_encodings
        
        results = service.process_frame(mock_frame)
        
        assert len(results) == 1
        name, location, marked = results[0]
        assert name == "Unknown"
        assert location == face_location
        assert marked is False
    
    def test_process_frame_no_faces(self, mock_repos):
        """Test frame processing with no faces detected"""
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        mock_repos['face_detector'].detect_faces.return_value = []
        
        service = RecognitionService(**mock_repos)
        results = service.process_frame(mock_frame)
        
        assert len(results) == 0
    
    def test_process_frame_multiple_faces(self, mock_repos, sample_students, sample_encodings):
        """Test frame processing with multiple faces"""
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        face_locations = [(100, 200, 300, 150), (100, 400, 300, 350)]
        test_encodings = [np.random.rand(128), np.random.rand(128)]
        
        # Setup mocks - first face matches, second doesn't
        mock_repos['face_detector'].detect_faces.return_value = face_locations
        mock_repos['face_detector'].generate_encodings_batch.return_value = test_encodings
        
        # First call returns good match, second returns poor match
        mock_repos['face_detector'].face_distance.side_effect = [
            np.array([0.05, 0.08, 0.06, 0.07, 0.09]),  # Good match
            np.array([0.8, 0.85, 0.9, 0.88, 0.92])      # Poor match
        ]
        
        mock_repos['attendance_repo'].exists.return_value = False
        mock_repos['attendance_repo'].create.return_value = 1
        
        service = RecognitionService(**mock_repos)
        service.known_encodings = sample_encodings
        service.student_cache = {s.nis: s for s in sample_students}
        
        results = service.process_frame(mock_frame)
        
        assert len(results) == 2
        # First face should be recognized
        assert results[0][0] != "Unknown"
        # Second face should be unknown
        assert results[1][0] == "Unknown"
    
    def test_reload_encodings(self, mock_repos, sample_encodings, sample_students):
        """Test reloading encodings"""
        mock_repos['encoding_repo'].get_all.return_value = sample_encodings
        mock_repos['student_repo'].get_all.return_value = sample_students
        
        service = RecognitionService(**mock_repos)
        result = service.reload_encodings()
        
        assert result is True
        assert service.known_encodings == sample_encodings
    
    def test_get_student_info_from_cache(self, mock_repos, sample_students):
        """Test getting student info from cache"""
        student = sample_students[0]
        
        service = RecognitionService(**mock_repos)
        service.student_cache = {student.nis: student}
        
        result = service.get_student_info(student.nis)
        
        assert result == student
        mock_repos['student_repo'].get_by_nis.assert_not_called()
    
    def test_get_student_info_from_database(self, mock_repos, sample_students):
        """Test getting student info from database"""
        student = sample_students[0]
        mock_repos['student_repo'].get_by_nis.return_value = student
        
        service = RecognitionService(**mock_repos)
        result = service.get_student_info(student.nis)
        
        assert result == student
        assert student.nis in service.student_cache
        mock_repos['student_repo'].get_by_nis.assert_called_once_with(student.nis)
    
    def test_get_student_info_not_found(self, mock_repos):
        """Test getting student info when not found"""
        mock_repos['student_repo'].get_by_nis.return_value = None
        
        service = RecognitionService(**mock_repos)
        result = service.get_student_info("99999")
        
        assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
