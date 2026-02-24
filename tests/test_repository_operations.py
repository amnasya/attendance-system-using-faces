"""Unit tests for repository operations

This test suite focuses on specific scenarios, edge cases, and error handling
for StudentRepository, AttendanceRepository, and EncodingRepository.
"""
import os
import tempfile
import sqlite3
import csv
from datetime import datetime, date, time
from pathlib import Path
from contextlib import contextmanager

import pytest
import numpy as np

from src.models.student import Student
from src.models.attendance import Attendance
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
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


@contextmanager
def temp_encodings_file():
    """Context manager for creating a temporary encodings file for testing"""
    fd, encodings_path = tempfile.mkstemp(suffix='.pkl')
    os.close(fd)
    
    try:
        yield encodings_path
    finally:
        if os.path.exists(encodings_path):
            os.unlink(encodings_path)


# ============================================================================
# StudentRepository Unit Tests
# ============================================================================

class TestStudentRepositoryCRUD:
    """Unit tests for StudentRepository CRUD operations"""
    
    def test_create_student_with_valid_data(self):
        """Test creating a student with valid data succeeds"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            student = Student(
                nis="12345",
                name="John Doe",
                class_name="10A",
                registered_date=datetime.now(),
                num_encodings=10
            )
            
            result = repository.create(student)
            
            assert result is True
            assert repository.exists("12345")
    
    def test_create_duplicate_nis_raises_value_error(self):
        """Test creating a student with duplicate NIS raises ValueError"""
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
            
            repository.create(student1)
            
            with pytest.raises(ValueError, match="already exists"):
                repository.create(student2)
    
    def test_get_by_nis_returns_none_for_nonexistent_student(self):
        """Test retrieving non-existent student returns None"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            result = repository.get_by_nis("99999")
            
            assert result is None
    
    def test_get_all_returns_empty_list_for_empty_database(self):
        """Test get_all returns empty list when no students exist"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            result = repository.get_all()
            
            assert result == []
    
    def test_get_all_returns_all_students_sorted_by_name(self):
        """Test get_all returns all students sorted by name"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            students = [
                Student("001", "Charlie", "10A", datetime.now(), 5),
                Student("002", "Alice", "10B", datetime.now(), 5),
                Student("003", "Bob", "10C", datetime.now(), 5)
            ]
            
            for student in students:
                repository.create(student)
            
            result = repository.get_all()
            
            assert len(result) == 3
            assert result[0].name == "Alice"
            assert result[1].name == "Bob"
            assert result[2].name == "Charlie"
    
    def test_update_nonexistent_student_returns_false(self):
        """Test updating non-existent student returns False"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            student = Student("99999", "Ghost", "10A", datetime.now(), 0)
            
            result = repository.update(student)
            
            assert result is False
    
    def test_update_existing_student_returns_true(self):
        """Test updating existing student returns True"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            student = Student("12345", "John Doe", "10A", datetime.now(), 10)
            repository.create(student)
            
            student.name = "John Smith"
            result = repository.update(student)
            
            assert result is True
    
    def test_delete_nonexistent_student_returns_false(self):
        """Test deleting non-existent student returns False"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            result = repository.delete("99999")
            
            assert result is False
    
    def test_delete_existing_student_returns_true(self):
        """Test deleting existing student returns True"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            student = Student("12345", "John Doe", "10A", datetime.now(), 10)
            repository.create(student)
            
            result = repository.delete("12345")
            
            assert result is True
            assert not repository.exists("12345")
    
    def test_exists_returns_false_for_nonexistent_student(self):
        """Test exists returns False for non-existent student"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            result = repository.exists("99999")
            
            assert result is False
    
    def test_exists_returns_true_for_existing_student(self):
        """Test exists returns True for existing student"""
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            student = Student("12345", "John Doe", "10A", datetime.now(), 10)
            repository.create(student)
            
            result = repository.exists("12345")
            
            assert result is True


class TestStudentRepositoryErrorHandling:
    """Unit tests for StudentRepository error handling"""
    
    def test_database_connection_with_invalid_path(self):
        """Test repository handles invalid database path"""
        # Use a path that doesn't exist and can't be created
        invalid_path = "/nonexistent/path/to/database.db"
        repository = StudentRepository(db_path=invalid_path)
        
        # Should raise an error when trying to connect
        with pytest.raises(sqlite3.OperationalError):
            repository.exists("12345")


# ============================================================================
# AttendanceRepository Unit Tests
# ============================================================================

class TestAttendanceRepositoryCRUD:
    """Unit tests for AttendanceRepository CRUD operations"""
    
    def test_create_attendance_with_valid_data(self):
        """Test creating attendance record with valid data succeeds"""
        with temp_database() as db_path:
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
            
            result = repository.create(attendance)
            
            assert result is not None
            assert isinstance(result, int)
            assert result > 0
    
    def test_create_duplicate_attendance_raises_value_error(self):
        """Test creating duplicate attendance for same student and date raises ValueError"""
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
            
            repository.create(attendance1)
            
            with pytest.raises(ValueError, match="already recorded"):
                repository.create(attendance2)
    
    def test_get_by_id_returns_none_for_nonexistent_record(self):
        """Test retrieving non-existent attendance record returns None"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            result = repository.get_by_id(99999)
            
            assert result is None
    
    def test_get_by_date_returns_empty_list_for_no_records(self):
        """Test get_by_date returns empty list when no records exist for date"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            result = repository.get_by_date(date(2024, 1, 15))
            
            assert result == []
    
    def test_get_by_date_returns_all_records_for_date(self):
        """Test get_by_date returns all attendance records for specific date"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            target_date = date(2024, 1, 15)
            
            # Create attendance records for target date
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=target_date, time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="002", student_name="Bob", class_name="10B", date=target_date, time=time(8, 15), status="Present"))
            
            # Create attendance for different date
            repository.create(Attendance(nis="003", student_name="Charlie", class_name="10C", date=date(2024, 1, 16), time=time(8, 0), status="Present"))
            
            result = repository.get_by_date(target_date)
            
            assert len(result) == 2
            assert all(r.date == target_date for r in result)
    
    def test_get_by_student_with_no_date_range(self):
        """Test get_by_student returns all records for student without date filter"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Create multiple attendance records for same student
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 11), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 12), time=time(8, 0), status="Present"))
            
            # Create record for different student
            repository.create(Attendance(nis="67890", student_name="Jane", class_name="10B", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            
            result = repository.get_by_student("12345")
            
            assert len(result) == 3
            assert all(r.nis == "12345" for r in result)
    
    def test_get_by_student_with_date_range(self):
        """Test get_by_student filters by date range correctly"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Create attendance records across multiple dates
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 20), time=time(8, 0), status="Present"))
            
            result = repository.get_by_student("12345", start_date=date(2024, 1, 12), end_date=date(2024, 1, 18))
            
            assert len(result) == 1
            assert result[0].date == date(2024, 1, 15)
    
    def test_get_by_class_filters_correctly(self):
        """Test get_by_class returns only records for specified class"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            target_date = date(2024, 1, 15)
            
            # Create attendance for different classes
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=target_date, time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="002", student_name="Bob", class_name="10A", date=target_date, time=time(8, 15), status="Present"))
            repository.create(Attendance(nis="003", student_name="Charlie", class_name="10B", date=target_date, time=time(8, 0), status="Present"))
            
            result = repository.get_by_class("10A")
            
            assert len(result) == 2
            assert all(r.class_name == "10A" for r in result)
    
    def test_get_by_date_range_filters_correctly(self):
        """Test get_by_date_range returns records within date range"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Create attendance across multiple dates
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="002", student_name="Bob", class_name="10B", date=date(2024, 1, 15), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="003", student_name="Charlie", class_name="10C", date=date(2024, 1, 20), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="004", student_name="David", class_name="10D", date=date(2024, 1, 25), time=time(8, 0), status="Present"))
            
            result = repository.get_by_date_range(date(2024, 1, 12), date(2024, 1, 22))
            
            assert len(result) == 2
            assert all(date(2024, 1, 12) <= r.date <= date(2024, 1, 22) for r in result)
    
    def test_exists_returns_false_for_nonexistent_attendance(self):
        """Test exists returns False when no attendance for student on date"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            result = repository.exists("12345", date(2024, 1, 15))
            
            assert result is False
    
    def test_exists_returns_true_for_existing_attendance(self):
        """Test exists returns True when attendance exists for student on date"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            target_date = date(2024, 1, 15)
            repository.create(Attendance(nis="12345", student_name="John", class_name="10A", date=target_date, time=time(8, 0), status="Present"))
            
            result = repository.exists("12345", target_date)
            
            assert result is True
    
    def test_delete_nonexistent_attendance_returns_false(self):
        """Test deleting non-existent attendance returns False"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            result = repository.delete(99999)
            
            assert result is False
    
    def test_delete_existing_attendance_returns_true(self):
        """Test deleting existing attendance returns True"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            attendance_id = repository.create(
                Attendance(nis="12345", student_name="John", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present")
            )
            
            result = repository.delete(attendance_id)
            
            assert result is True
            assert repository.get_by_id(attendance_id) is None


class TestAttendanceRepositoryQueryMethods:
    """Unit tests for AttendanceRepository query methods"""
    
    def test_query_with_only_start_date(self):
        """Test querying with only start_date returns records from that date onwards"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 20), time=time(8, 0), status="Present"))
            
            result = repository.get_by_student("001", start_date=date(2024, 1, 15))
            
            assert len(result) == 2
            assert all(r.date >= date(2024, 1, 15) for r in result)
    
    def test_query_with_only_end_date(self):
        """Test querying with only end_date returns records up to that date"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 20), time=time(8, 0), status="Present"))
            
            result = repository.get_by_student("001", end_date=date(2024, 1, 15))
            
            assert len(result) == 2
            assert all(r.date <= date(2024, 1, 15) for r in result)
    
    def test_query_returns_results_in_descending_order(self):
        """Test query methods return results in descending date/time order"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 10), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present"))
            repository.create(Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 20), time=time(8, 0), status="Present"))
            
            result = repository.get_by_student("001")
            
            assert result[0].date == date(2024, 1, 20)
            assert result[1].date == date(2024, 1, 15)
            assert result[2].date == date(2024, 1, 10)


class TestAttendanceRepositoryCSVExport:
    """Unit tests for AttendanceRepository CSV export functionality"""
    
    def test_export_to_csv_creates_file(self):
        """Test export_to_csv creates CSV file with correct data"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            # Create attendance records
            records = [
                Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present", id=1),
                Attendance(2, "002", "Bob", "10B", date(2024, 1, 15), time(8, 15), "Present")
            ]
            
            # Export to temporary CSV file
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv') as f:
                csv_path = f.name
            
            try:
                result = repository.export_to_csv(records, csv_path)
                
                assert result is True
                assert os.path.exists(csv_path)
                
                # Verify CSV content
                with open(csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    
                    assert len(rows) == 2
                    assert rows[0]['nis'] == "001"
                    assert rows[0]['student_name'] == "Alice"
                    assert rows[1]['nis'] == "002"
                    assert rows[1]['student_name'] == "Bob"
            finally:
                if os.path.exists(csv_path):
                    os.unlink(csv_path)
    
    def test_export_empty_list_creates_empty_csv(self):
        """Test exporting empty list creates CSV with headers only"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv') as f:
                csv_path = f.name
            
            try:
                result = repository.export_to_csv([], csv_path)
                
                assert result is True
                assert os.path.exists(csv_path)
                
                # Verify CSV has headers but no data rows
                with open(csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    
                    assert len(rows) == 0
            finally:
                if os.path.exists(csv_path):
                    os.unlink(csv_path)
    
    def test_export_creates_directory_if_not_exists(self):
        """Test export creates parent directory if it doesn't exist"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            
            records = [
                Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present", id=1)
            ]
            
            # Create path with non-existent directory
            temp_dir = tempfile.mkdtemp()
            csv_path = os.path.join(temp_dir, "subdir", "attendance.csv")
            
            try:
                result = repository.export_to_csv(records, csv_path)
                
                assert result is True
                assert os.path.exists(csv_path)
            finally:
                if os.path.exists(csv_path):
                    os.unlink(csv_path)
                if os.path.exists(os.path.dirname(csv_path)):
                    os.rmdir(os.path.dirname(csv_path))
                if os.path.exists(temp_dir):
                    os.rmdir(temp_dir)


class TestAttendanceRepositoryErrorHandling:
    """Unit tests for AttendanceRepository error handling"""
    
    def test_database_connection_with_invalid_path(self):
        """Test repository handles invalid database path"""
        invalid_path = "/nonexistent/path/to/database.db"
        repository = AttendanceRepository(db_path=invalid_path)
        
        with pytest.raises(sqlite3.OperationalError):
            repository.exists("12345", date(2024, 1, 15))
    
    def test_export_to_invalid_path_returns_false(self):
        """Test export to invalid path returns False"""
        with temp_database() as db_path:
            repository = AttendanceRepository(db_path=db_path)
            records = [
                Attendance(nis="001", student_name="Alice", class_name="10A", date=date(2024, 1, 15), time=time(8, 0), status="Present", id=1)
            ]
            
            # Try to export to invalid path (read-only root on Unix-like systems)
            invalid_path = "/root/cannot_write_here.csv" if os.name != 'nt' else "Z:\\invalid\\path.csv"
            
            result = repository.export_to_csv(records, invalid_path)
            
            assert result is False


# ============================================================================
# EncodingRepository Unit Tests
# ============================================================================

class TestEncodingRepositoryCRUD:
    """Unit tests for EncodingRepository CRUD operations"""
    
    def test_save_encodings_with_valid_data(self):
        """Test saving face encodings with valid data succeeds"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            encodings = [np.random.rand(128) for _ in range(5)]
            
            result = repository.save("12345", encodings)
            
            assert result is True
            assert repository.exists("12345")
    
    def test_save_empty_encodings_raises_value_error(self):
        """Test saving empty encodings list raises ValueError"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            with pytest.raises(ValueError, match="cannot be empty"):
                repository.save("12345", [])
    
    def test_save_invalid_encodings_raises_value_error(self):
        """Test saving non-numpy array encodings raises ValueError"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            with pytest.raises(ValueError, match="must be numpy arrays"):
                repository.save("12345", ["not", "numpy", "arrays"])
    
    def test_get_returns_none_for_nonexistent_student(self):
        """Test retrieving encodings for non-existent student returns None"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.get("99999")
            
            assert result is None
    
    def test_get_returns_saved_encodings(self):
        """Test retrieving encodings returns the saved data"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            original_encodings = [np.random.rand(128) for _ in range(3)]
            
            repository.save("12345", original_encodings)
            retrieved_encodings = repository.get("12345")
            
            assert retrieved_encodings is not None
            assert len(retrieved_encodings) == 3
            assert all(isinstance(enc, np.ndarray) for enc in retrieved_encodings)
            # Verify encodings match (within floating point precision)
            for orig, retr in zip(original_encodings, retrieved_encodings):
                assert np.allclose(orig, retr)
    
    def test_get_all_returns_empty_dict_for_empty_file(self):
        """Test get_all returns empty dict when no encodings exist"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.get_all()
            
            assert result == {}
    
    def test_get_all_returns_all_encodings(self):
        """Test get_all returns all stored encodings"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            repository.save("001", [np.random.rand(128)])
            repository.save("002", [np.random.rand(128)])
            repository.save("003", [np.random.rand(128)])
            
            result = repository.get_all()
            
            assert len(result) == 3
            assert "001" in result
            assert "002" in result
            assert "003" in result
    
    def test_delete_nonexistent_encodings_returns_false(self):
        """Test deleting non-existent encodings returns False"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.delete("99999")
            
            assert result is False
    
    def test_delete_existing_encodings_returns_true(self):
        """Test deleting existing encodings returns True"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            repository.save("12345", [np.random.rand(128)])
            
            result = repository.delete("12345")
            
            assert result is True
            assert not repository.exists("12345")
    
    def test_exists_returns_false_for_nonexistent_encodings(self):
        """Test exists returns False for non-existent encodings"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.exists("99999")
            
            assert result is False
    
    def test_exists_returns_true_for_existing_encodings(self):
        """Test exists returns True for existing encodings"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            repository.save("12345", [np.random.rand(128)])
            
            result = repository.exists("12345")
            
            assert result is True
    
    def test_update_overwrites_existing_encodings(self):
        """Test update replaces existing encodings with new ones"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Save initial encodings
            initial_encodings = [np.random.rand(128) for _ in range(3)]
            repository.save("12345", initial_encodings)
            
            # Update with new encodings
            new_encodings = [np.random.rand(128) for _ in range(5)]
            result = repository.update("12345", new_encodings)
            
            assert result is True
            
            # Verify new encodings are stored
            retrieved = repository.get("12345")
            assert len(retrieved) == 5
            for new, retr in zip(new_encodings, retrieved):
                assert np.allclose(new, retr)
    
    def test_count_returns_zero_for_empty_file(self):
        """Test count returns 0 when no encodings exist"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.count()
            
            assert result == 0
    
    def test_count_returns_correct_number(self):
        """Test count returns correct number of students with encodings"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            repository.save("001", [np.random.rand(128)])
            repository.save("002", [np.random.rand(128)])
            repository.save("003", [np.random.rand(128)])
            
            result = repository.count()
            
            assert result == 3
    
    def test_verify_integrity_returns_true_for_valid_file(self):
        """Test verify_integrity returns True for valid encodings file"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            repository.save("12345", [np.random.rand(128)])
            
            result = repository.verify_integrity()
            
            assert result is True
    
    def test_verify_integrity_returns_false_for_corrupted_file(self):
        """Test verify_integrity returns False for corrupted file"""
        with temp_encodings_file() as encodings_path:
            # Write invalid data to file
            with open(encodings_path, 'w') as f:
                f.write("This is not valid pickle data")
            
            repository = EncodingRepository(encodings_path=encodings_path)
            
            result = repository.verify_integrity()
            
            assert result is False


class TestEncodingRepositoryErrorHandling:
    """Unit tests for EncodingRepository error handling"""
    
    def test_load_corrupted_file_raises_io_error(self):
        """Test loading corrupted encodings file raises IOError"""
        with temp_encodings_file() as encodings_path:
            # Write invalid data to file
            with open(encodings_path, 'w') as f:
                f.write("This is not valid pickle data")
            
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Attempting to load should raise IOError
            with pytest.raises(IOError, match="Corrupted encodings file"):
                repository._load_encodings()
    
    def test_save_to_readonly_path_raises_io_error(self):
        """Test saving to read-only path raises IOError"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Make file read-only
            os.chmod(encodings_path, 0o444)
            
            try:
                encodings = [np.random.rand(128)]
                
                with pytest.raises(IOError, match="Failed to save encodings"):
                    repository.save("12345", encodings)
            finally:
                # Restore write permissions for cleanup
                os.chmod(encodings_path, 0o644)
    
    def test_atomic_save_cleans_up_temp_file_on_error(self):
        """Test that temporary file is cleaned up if save fails"""
        with temp_encodings_file() as encodings_path:
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # Make directory read-only to cause save to fail
            encodings_dir = os.path.dirname(encodings_path)
            original_mode = os.stat(encodings_dir).st_mode
            
            try:
                os.chmod(encodings_dir, 0o555)
                
                encodings = [np.random.rand(128)]
                
                try:
                    repository.save("12345", encodings)
                except IOError:
                    pass  # Expected to fail
                
                # Verify no .tmp files left behind
                temp_file = encodings_path + '.tmp'
                assert not os.path.exists(temp_file), "Temporary file should be cleaned up"
            finally:
                # Restore permissions
                os.chmod(encodings_dir, original_mode)
    
    def test_repository_handles_missing_encodings_file(self):
        """Test repository creates empty encodings file if missing"""
        with tempfile.TemporaryDirectory() as temp_dir:
            encodings_path = os.path.join(temp_dir, "encodings.pkl")
            
            # File doesn't exist yet
            assert not os.path.exists(encodings_path)
            
            # Creating repository should initialize empty file
            repository = EncodingRepository(encodings_path=encodings_path)
            
            # File should now exist
            assert os.path.exists(encodings_path)
            
            # Should be able to use repository normally
            result = repository.get_all()
            assert result == {}
