"""Unit tests for error handling across camera and database failures

This test suite focuses on error handling for camera failures and database failures
across different components of the system.
"""

import os
import tempfile
import sqlite3
from datetime import datetime, date, time
from contextlib import contextmanager
from unittest.mock import Mock, patch, MagicMock
import sys

import pytest
import numpy as np
import cv2

# Mock face_recognition before importing
sys.modules['face_recognition'] = Mock()

from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.camera import CameraManager
from src.utils.init_db import create_database


@contextmanager
def temp_database():
    """Context manager for creating a temporary database for testing"""
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    try:
        import sys
        from io import StringIO
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        
        try:
            create_database(db_path=db_path, config={
                'database': {
                    'path': db_path,
                    'backup_enabled': False
                }
            })
        finally:
            sys.stdout = old_stdout
        
        yield db_path
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


# ============================================================================
# Camera Error Handling Tests
# ============================================================================

class TestCameraErrorHandling:
    """Comprehensive tests for camera failure scenarios"""
    
    @patch('cv2.VideoCapture')
    def test_camera_initialization_with_invalid_device_id(self, mock_video_capture):
        """Test camera initialization fails gracefully with invalid device ID"""
        # Setup mock to simulate camera not opening
        mock_camera = Mock()
        mock_camera.isOpened.return_value = False
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager(device_id=999)
        result = camera.initialize()
        
        assert result is False
        assert not camera.is_initialized()
        # Verify camera was attempted to be opened
        mock_video_capture.assert_called_once_with(999)
    
    @patch('cv2.VideoCapture')
    def test_camera_initialization_with_system_exception(self, mock_video_capture):
        """Test camera initialization handles system exceptions"""
        # Simulate system-level exception (e.g., no camera drivers)
        mock_video_capture.side_effect = OSError("No camera drivers found")
        
        camera = CameraManager(device_id=0)
        result = camera.initialize()
        
        assert result is False
        assert not camera.is_initialized()
    
    @patch('cv2.VideoCapture')
    def test_camera_initialization_with_permission_error(self, mock_video_capture):
        """Test camera initialization handles permission errors"""
        # Simulate permission denied error
        mock_video_capture.side_effect = PermissionError("Camera access denied")
        
        camera = CameraManager(device_id=0)
        result = camera.initialize()
        
        assert result is False
        assert not camera.is_initialized()
    
    @patch('cv2.VideoCapture')
    def test_frame_capture_after_camera_disconnection(self, mock_video_capture):
        """Test frame capture handles camera disconnection gracefully"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        
        # First read succeeds, subsequent reads fail (camera disconnected)
        dummy_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        mock_camera.read.side_effect = [
            (True, dummy_frame),
            (False, None),
            (False, None)
        ]
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        
        # First capture succeeds
        frame1 = camera.capture_frame()
        assert frame1 is not None
        
        # Subsequent captures fail gracefully
        frame2 = camera.capture_frame()
        assert frame2 is None
        
        frame3 = camera.capture_frame()
        assert frame3 is None
    
    @patch('cv2.VideoCapture')
    def test_frame_capture_with_read_exception(self, mock_video_capture):
        """Test frame capture handles read exceptions"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        
        # Simulate exception during read
        mock_camera.read.side_effect = RuntimeError("Camera buffer error")
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        frame = camera.capture_frame()
        
        assert frame is None
    
    @patch('cv2.VideoCapture')
    def test_camera_release_with_exception(self, mock_video_capture):
        """Test camera release propagates exceptions (current behavior)"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = True
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        
        # Simulate exception during release
        mock_camera.release.side_effect = Exception("Release error")
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        camera.initialize()
        
        # Current behavior: release propagates exceptions
        # Note: This could be improved to handle exceptions gracefully
        with pytest.raises(Exception, match="Release error"):
            camera.release()
    
    @patch('cv2.VideoCapture')
    def test_multiple_initialization_after_failure(self, mock_video_capture):
        """Test camera can be reinitialized after initial failure"""
        mock_camera = Mock()
        
        # First attempt fails, second succeeds
        call_count = [0]
        def is_opened_side_effect():
            call_count[0] += 1
            return call_count[0] > 1
        
        mock_camera.isOpened.side_effect = is_opened_side_effect
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        
        # First initialization fails
        result1 = camera.initialize()
        assert result1 is False
        
        # Second initialization succeeds
        result2 = camera.initialize()
        assert result2 is True
        assert camera.is_initialized()
    
    def test_frame_preprocessing_with_invalid_frame(self):
        """Test frame preprocessing with invalid input raises error (current behavior)"""
        camera = CameraManager()
        
        # Test with None - current behavior raises AttributeError
        # Note: This could be improved to return None or handle gracefully
        with pytest.raises(AttributeError):
            camera.preprocess_frame(None)
        
        # Test with empty array - current behavior may raise error
        empty_frame = np.array([])
        try:
            result = camera.preprocess_frame(empty_frame)
            # If it doesn't raise, verify it returns something
            assert result is not None
        except (ValueError, AttributeError):
            # Expected for invalid input
            pass
    
    @patch('cv2.VideoCapture')
    def test_camera_context_manager_with_initialization_failure(self, mock_video_capture):
        """Test camera context manager handles initialization failure"""
        mock_camera = Mock()
        mock_camera.isOpened.return_value = False
        mock_video_capture.return_value = mock_camera
        
        # Context manager should not raise exception even if initialization fails
        try:
            with CameraManager() as camera:
                assert not camera.is_initialized()
            # Should exit cleanly
            assert True
        except Exception:
            pytest.fail("Context manager should handle initialization failure gracefully")


# ============================================================================
# Database Error Handling Tests
# ============================================================================

class TestDatabaseErrorHandling:
    """Comprehensive tests for database failure scenarios"""
    
    def test_student_repository_with_nonexistent_database_path(self):
        """Test StudentRepository handles nonexistent database path"""
        invalid_path = "/nonexistent/directory/database.db"
        repository = StudentRepository(db_path=invalid_path)
        
        # Operations should raise appropriate errors
        with pytest.raises(sqlite3.OperationalError):
            repository.exists("12345")
    
    def test_student_repository_with_readonly_database(self):
        """Test StudentRepository handles read-only database"""
        with temp_database() as db_path:
            # Make database read-only
            os.chmod(db_path, 0o444)
            
            try:
                repository = StudentRepository(db_path=db_path)
                student = Student(
                    nis="12345",
                    name="John Doe",
                    class_name="10A",
                    registered_date=datetime.now(),
                    num_encodings=10
                )
                
                # Create operation should fail
                with pytest.raises(sqlite3.OperationalError):
                    repository.create(student)
            finally:
                # Restore permissions for cleanup
                os.chmod(db_path, 0o644)
    
    def test_student_repository_with_corrupted_database(self):
        """Test StudentRepository handles corrupted database"""
        fd, db_path = tempfile.mkstemp(suffix='.db')
        
        try:
            # Write invalid data to simulate corruption
            with os.fdopen(fd, 'w') as f:
                f.write("This is not a valid SQLite database")
            
            repository = StudentRepository(db_path=db_path)
            
            # Operations should raise database error
            with pytest.raises(sqlite3.DatabaseError):
                repository.exists("12345")
        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    def test_attendance_repository_with_nonexistent_database_path(self):
        """Test AttendanceRepository handles nonexistent database path"""
        invalid_path = "/nonexistent/directory/database.db"
        repository = AttendanceRepository(db_path=invalid_path)
        
        # Operations should raise appropriate errors
        with pytest.raises(sqlite3.OperationalError):
            repository.exists("12345", date(2024, 1, 15))
    
    def test_attendance_repository_with_readonly_database(self):
        """Test AttendanceRepository handles read-only database"""
        with temp_database() as db_path:
            # Make database read-only
            os.chmod(db_path, 0o444)
            
            try:
                repository = AttendanceRepository(db_path=db_path)
                attendance = Attendance(
                    id=None,
                    nis="12345",
                    student_name="John Doe",
                    class_name="10A",
                    date=date(2024, 1, 15),
                    time=time(8, 30, 0),
                    status="Present"
                )
                
                # Create operation should fail
                with pytest.raises(sqlite3.OperationalError):
                    repository.create(attendance)
            finally:
                # Restore permissions for cleanup
                os.chmod(db_path, 0o644)
    
    def test_attendance_repository_duplicate_entry_error(self):
        """Test AttendanceRepository handles duplicate entry correctly"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            attendance1 = Attendance(
                id=None,
                nis="12345",
                student_name="John Doe",
                class_name="10A",
                date=date(2024, 1, 15),
                time=time(8, 30, 0),
                status="Present"
            )
            
            attendance2 = Attendance(
                id=None,
                nis="12345",
                student_name="John Doe",
                class_name="10A",
                date=date(2024, 1, 15),
                time=time(9, 0, 0),
                status="Present"
            )
            
            # First create succeeds
            result1 = repository.create(attendance1)
            assert result1 is not None
            
            # Second create should raise ValueError
            with pytest.raises(ValueError, match="already recorded"):
                repository.create(attendance2)
    
    def test_student_repository_duplicate_nis_error(self):
        """Test StudentRepository handles duplicate NIS correctly"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            student1 = Student(
                nis="12345",
                name="John Doe",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=10
            )
            
            student2 = Student(
                nis="12345",
                name="Jane Smith",
                class_name="10B",
                registered_date=datetime.now(),
                num_encodings=5
            )
            
            # First create succeeds
            result1 = repository.create(student1)
            assert result1 is True
            
            # Second create should raise ValueError
            with pytest.raises(ValueError, match="already exists"):
                repository.create(student2)
    
    def test_database_connection_pool_exhaustion(self):
        """Test handling of database connection pool exhaustion"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Create multiple connections
            connections = []
            for i in range(10):
                try:
                    # Each operation should handle connections properly
                    repository.exists(f"student_{i}")
                except Exception as e:
                    pytest.fail(f"Should handle multiple connections: {e}")
    
    def test_attendance_csv_export_with_invalid_path(self):
        """Test CSV export handles invalid file path"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            records = [
                Attendance(
                    id=1,
                    nis="12345",
                    student_name="John Doe",
                    class_name="10A",
                    date=date(2024, 1, 15),
                    time=time(8, 30, 0),
                    status="Present"
                )
            ]
            
            # Try to export to invalid path
            invalid_path = "/root/cannot_write_here.csv" if os.name != 'nt' else "Z:\\invalid\\path.csv"
            result = repository.export_to_csv(records, invalid_path)
            
            # Should return False, not raise exception
            assert result is False
    
    def test_encoding_repository_with_corrupted_file(self):
        """Test EncodingRepository handles corrupted encodings file"""
        fd, encodings_path = tempfile.mkstemp(suffix='.pkl')
        
        try:
            # Write invalid data to simulate corruption
            with os.fdopen(fd, 'w') as f:
                f.write("This is not valid pickle data")
            
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Loading should raise IOError
            with pytest.raises(IOError, match="Corrupted encodings file"):
                repository._load_encodings()
        finally:
            if os.path.exists(encodings_path):
                os.unlink(encodings_path)
    
    def test_encoding_repository_with_readonly_file(self):
        """Test EncodingRepository handles read-only encodings file"""
        fd, encodings_path = tempfile.mkstemp(suffix='.pkl')
        os.close(fd)
        
        try:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Make file read-only
            os.chmod(encodings_path, 0o444)
            
            encodings = [np.random.rand(128)]
            
            # Current behavior: save returns False on error instead of raising
            # Note: The method catches exceptions and returns False
            result = repository.save("12345", encodings)
            assert result is False
        finally:
            # Restore permissions for cleanup
            os.chmod(encodings_path, 0o644)
            if os.path.exists(encodings_path):
                os.unlink(encodings_path)
    
    def test_database_transaction_rollback_on_error(self):
        """Test database transaction rollback on error"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            student = Student(
                nis="12345",
                name="John Doe",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=10
            )
            
            # Create student
            repository.create(student)
            
            # Verify student exists
            assert repository.exists("12345")
            
            # Try to create duplicate (should fail)
            duplicate = Student(
                nis="12345",
                name="Jane Smith",
                class_name="10B",
                registered_date=datetime.now(),
                num_encodings=5
            )
            
            with pytest.raises(ValueError):
                repository.create(duplicate)
            
            # Original student should still exist unchanged
            retrieved = repository.get_by_nis("12345")
            assert retrieved is not None
            assert retrieved.name == "John Doe"
            assert retrieved.class_name == "10A"


# ============================================================================
# Integration Tests for Error Handling
# ============================================================================

class TestIntegratedErrorHandling:
    """Tests for error handling across multiple components"""
    
    @patch('cv2.VideoCapture')
    def test_camera_failure_during_registration_workflow(self, mock_video_capture):
        """Test registration workflow handles camera failure gracefully"""
        # Simulate camera failure
        mock_camera = Mock()
        mock_camera.isOpened.return_value = False
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        result = camera.initialize()
        
        # Camera initialization should fail
        assert result is False
        
        # System should handle this gracefully without crashing
        assert not camera.is_initialized()
    
    def test_database_failure_during_attendance_recording(self):
        """Test attendance recording handles database failure gracefully"""
        # Use invalid database path
        invalid_path = "/nonexistent/database.db"
        repository = AttendanceRepository(db_path=invalid_path)
        
        attendance = Attendance(
            id=None,
            nis="12345",
            student_name="John Doe",
            class_name="10A",
            date=date(2024, 1, 15),
            time=time(8, 30, 0),
            status="Present"
        )
        
        # Should raise appropriate error
        with pytest.raises(sqlite3.OperationalError):
            repository.create(attendance)
    
    def test_concurrent_database_access_error_handling(self):
        """Test handling of concurrent database access"""
        with temp_database() as db_path:
            repo1 = StudentRepository(db_path=db_path)
            repo2 = StudentRepository(db_path=db_path)
            
            student = Student(
                nis="12345",
                name="John Doe",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=10
            )
            
            # Both repositories should be able to access database
            repo1.create(student)
            
            # Second repository should see the student
            assert repo2.exists("12345")
    
    @patch('cv2.VideoCapture')
    def test_recovery_after_camera_reconnection(self, mock_video_capture):
        """Test system can recover after camera reconnection"""
        mock_camera = Mock()
        
        # Simulate camera disconnection and reconnection
        call_count = [0]
        def is_opened_side_effect():
            call_count[0] += 1
            # Fail first 2 times, succeed after
            return call_count[0] > 2
        
        mock_camera.isOpened.side_effect = is_opened_side_effect
        mock_camera.get.side_effect = lambda prop: {
            cv2.CAP_PROP_FRAME_WIDTH: 1280,
            cv2.CAP_PROP_FRAME_HEIGHT: 720,
            cv2.CAP_PROP_FPS: 30
        }.get(prop, 0)
        mock_video_capture.return_value = mock_camera
        
        camera = CameraManager()
        
        # First attempts fail
        assert camera.initialize() is False
        assert camera.initialize() is False
        
        # After "reconnection", initialization succeeds
        assert camera.initialize() is True
        assert camera.is_initialized()
