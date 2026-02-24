"""
End-to-End Integration Tests for Face Attendance System

This module tests complete user workflows, system under load, error recovery,
data consistency, and backup/restore functionality.

Task 22.1: Write additional end-to-end integration tests
- Test complete user workflows (register student, mark attendance, view reports)
- Test system under load (multiple simultaneous recognitions)
- Test error recovery scenarios (database failure, camera failure)
- Test data consistency across all modules
- Test backup and restore functionality
"""

import pytest
import os
import tempfile
import sqlite3
import shutil
import numpy as np
from pathlib import Path
from datetime import date, time, datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import threading
import time as time_module

from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.repositories.user_repository import UserRepository
from src.services.registration_service import RegistrationService
from src.services.recognition_service import RecognitionService
from src.services.reporting_service import ReportingService
from src.services.auth_service import AuthService
from src.utils.backup_db import DatabaseBackupManager
from src.utils.init_db import create_database


@pytest.fixture
def temp_environment():
    """Create a complete temporary environment for testing"""
    temp_dir = tempfile.mkdtemp()
    
    # Create directory structure
    db_dir = Path(temp_dir) / "database"
    backup_dir = Path(temp_dir) / "database" / "backups"
    encodings_dir = Path(temp_dir) / "encodings"
    dataset_dir = Path(temp_dir) / "dataset"
    
    db_dir.mkdir(parents=True)
    backup_dir.mkdir(parents=True)
    encodings_dir.mkdir(parents=True)
    dataset_dir.mkdir(parents=True)
    
    db_path = db_dir / "fass.db"
    encodings_path = encodings_dir / "encodings.pkl"
    
    # Initialize database
    create_database(db_path=str(db_path), config={
        'database': {'path': str(db_path), 'backup_enabled': False}
    })
    
    yield {
        'temp_dir': temp_dir,
        'db_path': str(db_path),
        'backup_dir': str(backup_dir),
        'encodings_path': str(encodings_path),
        'dataset_dir': str(dataset_dir)
    }
    
    # Cleanup
    shutil.rmtree(temp_dir)


class TestCompleteUserWorkflows:
    """Test complete user workflows from registration to reporting"""
    
    def test_complete_workflow_register_recognize_report(self, temp_environment):
        """
        Test complete workflow: register student → mark attendance → view reports
        
        This test verifies the entire system workflow:
        1. Register a new student with facial data
        2. Recognize the student and mark attendance
        3. View attendance reports
        4. Export attendance data
        """
        env = temp_environment
        
        # Initialize repositories
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        user_repo = UserRepository(env['db_path'])
        
        # Step 1: Register a student
        test_student = Student(
            nis="2024001",
            name="Alice Johnson",
            class_name="10A",
            num_encodings=10
        )
        
        # Create student in database
        success = student_repo.create(test_student)
        assert success is True, "Student registration should succeed"
        
        # Generate and save face encodings
        mock_encodings = [np.random.rand(128) for _ in range(10)]
        encoding_repo.save(test_student.nis, mock_encodings)
        
        # Verify student was registered
        saved_student = student_repo.get_by_nis(test_student.nis)
        assert saved_student is not None
        assert saved_student.name == test_student.name
        
        # Verify encodings were saved
        saved_encodings = encoding_repo.get(test_student.nis)
        assert saved_encodings is not None
        assert len(saved_encodings) == 10
        
        # Step 2: Mark attendance (simulate recognition)
        today = date.today()
        attendance_record = Attendance(
            nis=test_student.nis,
            student_name=test_student.name,
            class_name=test_student.class_name,
            date=today,
            time=time(8, 0, 0),
            status="Present"
        )
        
        result = attendance_repo.create(attendance_record)
        assert result is not None, "Attendance marking should succeed"
        
        # Verify attendance was recorded
        today_attendance = attendance_repo.get_by_date(today)
        assert len(today_attendance) == 1
        assert today_attendance[0].nis == test_student.nis
        
        # Step 3: View reports
        reporting_service = ReportingService(attendance_repo, student_repo)
        
        # Get daily attendance
        daily_report = reporting_service.get_daily_attendance(today)
        assert len(daily_report) == 1
        assert daily_report[0]['student_name'] == test_student.name
        
        # Get attendance statistics
        stats = reporting_service.get_attendance_statistics(today, today)
        assert stats['total_records'] == 1
        assert len(stats['by_student']) == 1
        
        # Step 4: Export attendance data
        export_path = Path(env['temp_dir']) / "export.csv"
        success = attendance_repo.export_to_csv(today_attendance, str(export_path))
        assert success is True
        assert export_path.exists()
        
        # Verify exported data
        with open(export_path, 'r') as f:
            content = f.read()
            assert test_student.name in content
            assert test_student.nis in content
    
    def test_multi_student_workflow(self, temp_environment):
        """Test workflow with multiple students"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Register multiple students
        students = [
            Student(nis="2024001", name="Alice Johnson", class_name="10A", num_encodings=10),
            Student(nis="2024002", name="Bob Smith", class_name="10A", num_encodings=10),
            Student(nis="2024003", name="Charlie Brown", class_name="10B", num_encodings=10),
        ]
        
        for student in students:
            student_repo.create(student)
            mock_encodings = [np.random.rand(128) for _ in range(10)]
            encoding_repo.save(student.nis, mock_encodings)
        
        # Mark attendance for all students
        today = date.today()
        for i, student in enumerate(students):
            attendance = Attendance(
                nis=student.nis,
                student_name=student.name,
                class_name=student.class_name,
                date=today,
                time=time(8, i, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Verify all attendance records
        today_attendance = attendance_repo.get_by_date(today)
        assert len(today_attendance) == 3
        
        # Test filtering by class
        class_10a = [a for a in today_attendance if a.class_name == "10A"]
        assert len(class_10a) == 2
        
        class_10b = [a for a in today_attendance if a.class_name == "10B"]
        assert len(class_10b) == 1
        
        # Test reporting service
        reporting_service = ReportingService(attendance_repo, student_repo)
        
        # Get statistics for class 10A
        stats_10a = reporting_service.get_attendance_statistics(
            today, today, class_name="10A"
        )
        assert stats_10a['total_records'] == 2
        
        # Get statistics for class 10B
        stats_10b = reporting_service.get_attendance_statistics(
            today, today, class_name="10B"
        )
        assert stats_10b['total_records'] == 1


class TestSystemUnderLoad:
    """Test system behavior under load conditions"""
    
    def test_concurrent_attendance_marking(self, temp_environment):
        """
        Test multiple simultaneous attendance markings
        
        Simulates multiple students being recognized simultaneously
        """
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        
        # Create multiple students
        num_students = 20
        students = []
        for i in range(num_students):
            student = Student(
                nis=f"2024{i:03d}",
                name=f"Student {i}",
                class_name=f"10{chr(65 + i % 3)}",  # 10A, 10B, 10C
                num_encodings=10
            )
            student_repo.create(student)
            students.append(student)
        
        # Mark attendance concurrently using threads
        today = date.today()
        errors = []
        success_count = [0]  # Use list for mutable counter
        
        def mark_attendance(student, index):
            try:
                attendance = Attendance(
                    nis=student.nis,
                    student_name=student.name,
                    class_name=student.class_name,
                    date=today,
                    time=time(8, index % 60, 0),
                    status="Present"
                )
                result = attendance_repo.create(attendance)
                if result is not None:
                    success_count[0] += 1
            except Exception as e:
                errors.append(str(e))
        
        # Create threads
        threads = []
        for i, student in enumerate(students):
            thread = threading.Thread(target=mark_attendance, args=(student, i))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert success_count[0] == num_students, f"Expected {num_students} successful markings, got {success_count[0]}"
        
        # Verify all records in database
        today_attendance = attendance_repo.get_by_date(today)
        assert len(today_attendance) == num_students
        
        # Verify no duplicate records
        nis_list = [a.nis for a in today_attendance]
        assert len(nis_list) == len(set(nis_list)), "Duplicate attendance records found"
    
    def test_high_volume_recognition(self, temp_environment):
        """Test recognition service with many students"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Create many students (simulating large school)
        num_students = 100
        encodings_dict = {}
        
        for i in range(num_students):
            student = Student(
                nis=f"2024{i:04d}",
                name=f"Student {i}",
                class_name=f"1{i % 3}A",
                num_encodings=5
            )
            student_repo.create(student)
            
            # Create unique encodings for each student
            encodings = [np.random.rand(128) + i for _ in range(5)]
            encodings_dict[student.nis] = encodings
        
        # Save all encodings
        encoding_repo.save_encodings(encodings_dict)
        
        # Load encodings directly
        all_encodings = encoding_repo.get_all()
        
        # Verify all encodings loaded
        assert len(all_encodings) == num_students
        
        # Test that we can retrieve encodings for random students
        import random
        successful_retrievals = 0
        
        for _ in range(10):
            # Pick random student
            student_idx = random.randint(0, num_students - 1)
            test_nis = f"2024{student_idx:04d}"
            
            # Try to retrieve their encodings
            retrieved = encoding_repo.get(test_nis)
            
            if retrieved is not None and len(retrieved) == 5:
                successful_retrievals += 1
        
        # Should successfully retrieve most encodings
        assert successful_retrievals >= 8, f"Only retrieved {successful_retrievals}/10 student encodings"


class TestErrorRecovery:
    """Test error recovery scenarios"""
    
    def test_database_connection_failure_recovery(self, temp_environment):
        """Test recovery from database connection failure"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        
        # Create a student successfully
        student1 = Student(nis="2024001", name="Test Student 1", class_name="10A")
        success = student_repo.create(student1)
        assert success is True
        
        # Simulate database corruption by using invalid path
        corrupted_repo = StudentRepository("/invalid/path/database.db")
        
        # Try to create student with corrupted database - should raise exception
        student2 = Student(nis="2024002", name="Test Student 2", class_name="10A")
        try:
            success = corrupted_repo.create(student2)
            # If no exception, it should fail
            assert success is False
        except Exception:
            # Expected - database connection should fail
            pass
        
        # Original repository should still work
        student3 = Student(nis="2024003", name="Test Student 3", class_name="10A")
        success = student_repo.create(student3)
        assert success is True
        
        # Verify data integrity
        all_students = student_repo.get_all()
        assert len(all_students) == 2
        assert any(s.nis == "2024001" for s in all_students)
        assert any(s.nis == "2024003" for s in all_students)
    
    def test_encoding_file_corruption_recovery(self, temp_environment):
        """Test recovery from corrupted encoding file"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Create student and encodings
        student = Student(nis="2024001", name="Test Student", class_name="10A", num_encodings=10)
        student_repo.create(student)
        
        encodings = [np.random.rand(128) for _ in range(10)]
        encoding_repo.save(student.nis, encodings)
        
        # Verify encodings saved
        saved = encoding_repo.get(student.nis)
        assert saved is not None
        
        # Corrupt the encoding file
        with open(env['encodings_path'], 'w') as f:
            f.write("corrupted data")
        
        # Try to load encodings - should handle gracefully
        corrupted_encodings = encoding_repo.get(student.nis)
        assert corrupted_encodings is None or len(corrupted_encodings) == 0
        
        # Remove corrupted file and create fresh repository
        import os
        os.remove(env['encodings_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Should be able to save new encodings
        new_encodings = [np.random.rand(128) for _ in range(10)]
        success = encoding_repo.save(student.nis, new_encodings)
        assert success is True
        
        # Verify new encodings
        recovered = encoding_repo.get(student.nis)
        assert recovered is not None
        assert len(recovered) == 10
    
    def test_duplicate_attendance_error_handling(self, temp_environment):
        """Test handling of duplicate attendance attempts"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        
        # Create student
        student = Student(nis="2024001", name="Test Student", class_name="10A")
        student_repo.create(student)
        
        # Mark attendance first time
        today = date.today()
        attendance1 = Attendance(
            nis=student.nis,
            student_name=student.name,
            class_name=student.class_name,
            date=today,
            time=time(8, 0, 0),
            status="Present"
        )
        
        result1 = attendance_repo.create(attendance1)
        assert result1 is not None
        
        # Try to mark attendance again (duplicate)
        attendance2 = Attendance(
            nis=student.nis,
            student_name=student.name,
            class_name=student.class_name,
            date=today,
            time=time(8, 30, 0),
            status="Present"
        )
        
        # Should raise ValueError for duplicate
        try:
            result2 = attendance_repo.create(attendance2)
            assert False, "Duplicate attendance should raise ValueError"
        except ValueError as e:
            assert "already recorded" in str(e)
        
        # Verify only one record exists
        today_records = attendance_repo.get_by_date(today)
        assert len(today_records) == 1
        assert today_records[0].time == time(8, 0, 0)  # First record preserved
    
    def test_camera_failure_simulation(self, temp_environment):
        """Test handling of camera failures"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Create mock face detector that fails
        face_detector = Mock()
        face_detector.detect_faces.side_effect = Exception("Camera not available")
        
        # Create recognition service
        recognition_service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            face_detector=face_detector
        )
        
        # Try to process frame - should handle gracefully
        mock_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        try:
            results = recognition_service.process_frame(mock_frame)
            # Should return empty results or handle error gracefully
            assert isinstance(results, list)
        except Exception as e:
            # If exception is raised, it should be handled at a higher level
            assert "Camera" in str(e)


class TestDataConsistency:
    """Test data consistency across all modules"""
    
    def test_student_encoding_consistency(self, temp_environment):
        """Test consistency between student records and encodings"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Create students
        students = [
            Student(nis="2024001", name="Alice", class_name="10A", num_encodings=10),
            Student(nis="2024002", name="Bob", class_name="10B", num_encodings=8),
            Student(nis="2024003", name="Charlie", class_name="10A", num_encodings=12),
        ]
        
        for student in students:
            student_repo.create(student)
            encodings = [np.random.rand(128) for _ in range(student.num_encodings)]
            encoding_repo.save(student.nis, encodings)
        
        # Verify consistency
        for student in students:
            # Get student from database
            db_student = student_repo.get_by_nis(student.nis)
            assert db_student is not None
            
            # Get encodings from file
            encodings = encoding_repo.get(student.nis)
            assert encodings is not None
            
            # Verify count matches
            assert len(encodings) == db_student.num_encodings, \
                f"Encoding count mismatch for {student.nis}: DB says {db_student.num_encodings}, file has {len(encodings)}"
    
    def test_attendance_student_consistency(self, temp_environment):
        """Test consistency between attendance records and student data"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        
        # Create students
        students = [
            Student(nis="2024001", name="Alice Johnson", class_name="10A"),
            Student(nis="2024002", name="Bob Smith", class_name="10B"),
        ]
        
        for student in students:
            student_repo.create(student)
        
        # Mark attendance
        today = date.today()
        for student in students:
            attendance = Attendance(
                nis=student.nis,
                student_name=student.name,
                class_name=student.class_name,
                date=today,
                time=time(8, 0, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Verify consistency
        today_attendance = attendance_repo.get_by_date(today)
        
        for attendance_record in today_attendance:
            # Get corresponding student
            student = student_repo.get_by_nis(attendance_record.nis)
            
            # Verify data matches
            assert student is not None, f"Student {attendance_record.nis} not found"
            assert student.name == attendance_record.student_name
            assert student.class_name == attendance_record.class_name
    
    def test_cross_module_data_integrity(self, temp_environment):
        """Test data integrity across registration, recognition, and reporting"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        encoding_repo = EncodingRepository(env['encodings_path'])
        
        # Register students
        students = []
        for i in range(5):
            student = Student(
                nis=f"2024{i:03d}",
                name=f"Student {i}",
                class_name="10A",
                num_encodings=10
            )
            student_repo.create(student)
            encodings = [np.random.rand(128) for _ in range(10)]
            encoding_repo.save(student.nis, encodings)
            students.append(student)
        
        # Mark attendance for some students
        today = date.today()
        for i in range(3):  # Only first 3 students
            attendance = Attendance(
                nis=students[i].nis,
                student_name=students[i].name,
                class_name=students[i].class_name,
                date=today,
                time=time(8, i, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Use reporting service to get statistics
        reporting_service = ReportingService(attendance_repo, student_repo)
        stats = reporting_service.get_attendance_statistics(today, today)
        
        # Verify statistics
        assert stats['total_records'] == 3
        assert len(stats['by_student']) == 3
        
        # Get all students (should include those without attendance)
        all_students = student_repo.get_all()
        assert len(all_students) == 5
        
        # Verify encodings exist for all students
        for student in all_students:
            encodings = encoding_repo.get(student.nis)
            assert encodings is not None
            assert len(encodings) == 10
    
    def test_date_range_consistency(self, temp_environment):
        """Test data consistency across date ranges"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        
        # Create student
        student = Student(nis="2024001", name="Test Student", class_name="10A")
        student_repo.create(student)
        
        # Mark attendance for multiple days
        dates = [date.today() - timedelta(days=i) for i in range(5)]
        
        for d in dates:
            attendance = Attendance(
                nis=student.nis,
                student_name=student.name,
                class_name=student.class_name,
                date=d,
                time=time(8, 0, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Query by date range
        start_date = dates[-1]  # Oldest
        end_date = dates[0]     # Newest
        
        range_records = attendance_repo.get_by_date_range(start_date, end_date)
        
        # Should get all 5 records
        assert len(range_records) == 5
        
        # Verify all dates are within range
        for record in range_records:
            assert start_date <= record.date <= end_date
        
        # Verify no duplicates
        record_dates = [r.date for r in range_records]
        assert len(record_dates) == len(set(record_dates))


class TestBackupAndRestore:
    """Test backup and restore functionality"""
    
    def test_backup_preserves_all_data(self, temp_environment):
        """Test that backup preserves all data correctly"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        user_repo = UserRepository(env['db_path'])
        
        # Create test data
        students = [
            Student(nis="2024001", name="Alice", class_name="10A", num_encodings=10),
            Student(nis="2024002", name="Bob", class_name="10B", num_encodings=10),
        ]
        
        for student in students:
            student_repo.create(student)
        
        # Create attendance records
        today = date.today()
        for student in students:
            attendance = Attendance(
                nis=student.nis,
                student_name=student.name,
                class_name=student.class_name,
                date=today,
                time=time(8, 0, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Create user
        auth_service = AuthService(user_repo)
        auth_service.register_user("testuser", "password123", "teacher")
        
        # Create backup
        backup_manager = DatabaseBackupManager(
            db_path=env['db_path'],
            backup_dir=env['backup_dir']
        )
        
        success, backup_path = backup_manager.create_backup(verify=True)
        assert success is True
        assert backup_path is not None
        assert os.path.exists(backup_path)
        
        # Verify backup contains all data
        backup_conn = sqlite3.connect(backup_path)
        backup_cursor = backup_conn.cursor()
        
        # Check students
        backup_cursor.execute("SELECT COUNT(*) FROM students")
        student_count = backup_cursor.fetchone()[0]
        assert student_count == 2
        
        # Check attendance
        backup_cursor.execute("SELECT COUNT(*) FROM attendance")
        attendance_count = backup_cursor.fetchone()[0]
        assert attendance_count == 2
        
        # Check users
        backup_cursor.execute("SELECT COUNT(*) FROM users")
        user_count = backup_cursor.fetchone()[0]
        assert user_count == 1
        
        backup_conn.close()
    
    def test_restore_recovers_all_data(self, temp_environment):
        """Test that restore recovers all data correctly"""
        env = temp_environment
        
        student_repo = StudentRepository(env['db_path'])
        attendance_repo = AttendanceRepository(env['db_path'])
        
        # Create original data
        original_students = [
            Student(nis="2024001", name="Alice", class_name="10A", num_encodings=10),
            Student(nis="2024002", name="Bob", class_name="10B", num_encodings=10),
        ]
        
        for student in original_students:
            student_repo.create(student)
        
        today = date.today()
        for student in original_students:
            attendance = Attendance(
                nis=student.nis,
                student_name=student.name,
                class_name=student.class_name,
                date=today,
                time=time(8, 0, 0),
                status="Present"
            )
            attendance_repo.create(attendance)
        
        # Create backup
        backup_manager = DatabaseBackupManager(
            db_path=env['db_path'],
            backup_dir=env['backup_dir']
        )
        
        success, backup_path = backup_manager.create_backup(verify=True)
        assert success is True
        
        # Corrupt/delete original data
        conn = sqlite3.connect(env['db_path'])
        cursor = conn.cursor()
        cursor.execute("DELETE FROM students")
        cursor.execute("DELETE FROM attendance")
        conn.commit()
        conn.close()
        
        # Verify data is gone
        assert len(student_repo.get_all()) == 0
        assert len(attendance_repo.get_by_date(today)) == 0
        
        # Restore from backup
        success = backup_manager.restore_backup(backup_path, verify=True)
        assert success is True
        
        # Verify data is restored
        restored_students = student_repo.get_all()
        assert len(restored_students) == 2
        
        restored_attendance = attendance_repo.get_by_date(today)
        assert len(restored_attendance) == 2
        
