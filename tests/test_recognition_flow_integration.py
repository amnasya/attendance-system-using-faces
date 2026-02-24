"""Integration test for recognition flow

Tests the complete recognition workflow from camera to database.
"""

import pytest
import os
import tempfile
import numpy as np
from datetime import date, datetime
from unittest.mock import Mock, MagicMock, patch

from src.services.recognition_service import RecognitionService
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.models.student import Student
from src.utils.face_utils import FaceDetector
from src.utils.init_db import create_database


class TestRecognitionFlowIntegration:
    """Integration tests for the complete recognition workflow"""
    
    def test_complete_recognition_workflow(self):
        """
        Test complete recognition workflow from camera to database.
        
        This test verifies that:
        1. Face encodings can be loaded
        2. Faces can be detected in a frame
        3. Faces can be recognized
        4. Attendance can be recorded
        5. Data is persisted to database
        """
        # Create temporary database
        fd_db, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd_db)
        
        # Create temporary encodings file
        fd_enc, encodings_path = tempfile.mkstemp(suffix='.pkl')
        os.close(fd_enc)
        
        try:
            # Initialize database
            create_database(db_path=db_path, config={
                'database': {'path': db_path, 'backup_enabled': False}
            })
            
            # Create repositories
            student_repo = StudentRepository(db_path)
            attendance_repo = AttendanceRepository(db_path)
            encoding_repo = EncodingRepository(encodings_path)
            
            # Create test student
            test_student = Student(
                nis="1234567890",
                name="Test Student",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=1
            )
            
            # Save student to database
            student_repo.create(test_student)
            
            # Create and save face encoding
            test_encoding = np.random.rand(128)
            encodings_dict = {test_student.nis: [test_encoding]}
            encoding_repo.save_encodings(encodings_dict)
            
            # Create mock face detector
            face_detector = Mock(spec=FaceDetector)
            
            # Mock face detection to return one face
            face_location = (100, 200, 200, 100)  # (top, right, bottom, left)
            face_detector.detect_faces.return_value = [face_location]
            
            # Mock encoding generation to return our test encoding
            face_detector.generate_encodings_batch.return_value = [test_encoding]
            
            # Mock face distance to return low distance (high confidence)
            def mock_face_distance(known_encodings, test_enc):
                # Return very low distance for exact match
                distances = []
                for known_enc in known_encodings:
                    if np.array_equal(known_enc, test_enc):
                        distances.append(0.0)  # Perfect match
                    else:
                        distances.append(1.0)  # No match
                return np.array(distances)
            
            face_detector.face_distance = mock_face_distance
            
            # Create recognition service
            recognition_service = RecognitionService(
                student_repo=student_repo,
                attendance_repo=attendance_repo,
                encoding_repo=encoding_repo,
                face_detector=face_detector
            )
            
            # Load known encodings
            recognition_service.load_known_encodings()
            
            # Verify encodings were loaded
            assert len(recognition_service.known_encodings) == 1
            assert test_student.nis in recognition_service.known_encodings
            
            # Create a mock frame
            mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            
            # Process the frame
            results = recognition_service.process_frame(mock_frame)
            
            # Verify results
            assert len(results) == 1, "Should process one face"
            
            student_name, face_loc, attendance_marked = results[0]
            
            # Verify face was recognized
            assert student_name == test_student.name, f"Expected {test_student.name}, got {student_name}"
            assert face_loc == face_location, "Face location should match"
            assert attendance_marked is True, "Attendance should be marked"
            
            # Verify attendance was recorded in database
            today = date.today()
            attendance_records = attendance_repo.get_by_date(today)
            
            assert len(attendance_records) == 1, "Should have one attendance record"
            
            record = attendance_records[0]
            assert record.nis == test_student.nis
            assert record.student_name == test_student.name
            assert record.class_name == test_student.class_name
            assert record.date == today
            assert record.status == "Present"
            
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
            if os.path.exists(encodings_path):
                os.unlink(encodings_path)
    
    def test_recognition_with_unknown_face(self):
        """
        Test recognition workflow with an unknown face.
        
        Verifies that unknown faces are handled correctly and no attendance is recorded.
        """
        # Create temporary database
        fd_db, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd_db)
        
        # Create temporary encodings file
        fd_enc, encodings_path = tempfile.mkstemp(suffix='.pkl')
        os.close(fd_enc)
        
        try:
            # Initialize database
            create_database(db_path=db_path, config={
                'database': {'path': db_path, 'backup_enabled': False}
            })
            
            # Create repositories
            student_repo = StudentRepository(db_path)
            attendance_repo = AttendanceRepository(db_path)
            encoding_repo = EncodingRepository(encodings_path)
            
            # Create test student
            test_student = Student(
                nis="1234567890",
                name="Test Student",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=1
            )
            
            # Save student to database
            student_repo.create(test_student)
            
            # Create and save face encoding
            known_encoding = np.random.rand(128)
            encodings_dict = {test_student.nis: [known_encoding]}
            encoding_repo.save_encodings(encodings_dict)
            
            # Create mock face detector
            face_detector = Mock(spec=FaceDetector)
            
            # Mock face detection to return one face
            face_location = (100, 200, 200, 100)
            face_detector.detect_faces.return_value = [face_location]
            
            # Mock encoding generation to return a DIFFERENT encoding (unknown face)
            unknown_encoding = np.random.rand(128) + 10.0  # Very different
            face_detector.generate_encodings_batch.return_value = [unknown_encoding]
            
            # Mock face distance to return high distance (low confidence)
            def mock_face_distance(known_encodings, test_enc):
                distances = []
                for known_enc in known_encodings:
                    # Calculate actual distance
                    dist = np.linalg.norm(known_enc - test_enc)
                    distances.append(dist)
                return np.array(distances)
            
            face_detector.face_distance = mock_face_distance
            
            # Create recognition service
            recognition_service = RecognitionService(
                student_repo=student_repo,
                attendance_repo=attendance_repo,
                encoding_repo=encoding_repo,
                face_detector=face_detector
            )
            
            # Load known encodings
            recognition_service.load_known_encodings()
            
            # Create a mock frame
            mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            
            # Process the frame
            results = recognition_service.process_frame(mock_frame)
            
            # Verify results
            assert len(results) == 1, "Should process one face"
            
            student_name, face_loc, attendance_marked = results[0]
            
            # Verify face was NOT recognized
            assert student_name == "Unknown", f"Expected 'Unknown', got {student_name}"
            assert face_loc == face_location, "Face location should match"
            assert attendance_marked is False, "Attendance should NOT be marked for unknown face"
            
            # Verify NO attendance was recorded in database
            today = date.today()
            attendance_records = attendance_repo.get_by_date(today)
            
            assert len(attendance_records) == 0, "Should have no attendance records for unknown face"
            
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
            if os.path.exists(encodings_path):
                os.unlink(encodings_path)
    
    def test_duplicate_attendance_prevention(self):
        """
        Test that duplicate attendance is prevented.
        
        Verifies that attempting to mark attendance twice for the same student
        on the same day is prevented.
        """
        # Create temporary database
        fd_db, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd_db)
        
        # Create temporary encodings file
        fd_enc, encodings_path = tempfile.mkstemp(suffix='.pkl')
        os.close(fd_enc)
        
        try:
            # Initialize database
            create_database(db_path=db_path, config={
                'database': {'path': db_path, 'backup_enabled': False}
            })
            
            # Create repositories
            student_repo = StudentRepository(db_path)
            attendance_repo = AttendanceRepository(db_path)
            encoding_repo = EncodingRepository(encodings_path)
            
            # Create test student
            test_student = Student(
                nis="1234567890",
                name="Test Student",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=1
            )
            
            # Save student to database
            student_repo.create(test_student)
            
            # Create and save face encoding
            test_encoding = np.random.rand(128)
            encodings_dict = {test_student.nis: [test_encoding]}
            encoding_repo.save_encodings(encodings_dict)
            
            # Create mock face detector
            face_detector = Mock(spec=FaceDetector)
            face_location = (100, 200, 200, 100)
            face_detector.detect_faces.return_value = [face_location]
            face_detector.generate_encodings_batch.return_value = [test_encoding]
            
            def mock_face_distance(known_encodings, test_enc):
                distances = []
                for known_enc in known_encodings:
                    if np.array_equal(known_enc, test_enc):
                        distances.append(0.0)
                    else:
                        distances.append(1.0)
                return np.array(distances)
            
            face_detector.face_distance = mock_face_distance
            
            # Create recognition service
            recognition_service = RecognitionService(
                student_repo=student_repo,
                attendance_repo=attendance_repo,
                encoding_repo=encoding_repo,
                face_detector=face_detector
            )
            
            # Load known encodings
            recognition_service.load_known_encodings()
            
            # Create a mock frame
            mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            
            # Process the frame FIRST time
            results1 = recognition_service.process_frame(mock_frame)
            
            # Verify first attendance was marked
            assert len(results1) == 1
            _, _, attendance_marked1 = results1[0]
            assert attendance_marked1 is True, "First attendance should be marked"
            
            # Process the frame SECOND time (same day)
            results2 = recognition_service.process_frame(mock_frame)
            
            # Verify second attendance was NOT marked (duplicate)
            assert len(results2) == 1
            _, _, attendance_marked2 = results2[0]
            assert attendance_marked2 is False, "Second attendance should NOT be marked (duplicate)"
            
            # Verify only ONE attendance record exists
            today = date.today()
            attendance_records = attendance_repo.get_by_date(today)
            
            assert len(attendance_records) == 1, "Should have only one attendance record (no duplicates)"
            
        finally:
            # Cleanup
            if os.path.exists(db_path):
                os.unlink(db_path)
            if os.path.exists(encodings_path):
                os.unlink(encodings_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
