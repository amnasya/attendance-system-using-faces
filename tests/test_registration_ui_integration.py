"""Integration test for registration flow from UI to database"""

import pytest
import tempfile
import os
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
import numpy as np

from src.ui.registration_ui import RegistrationUI
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository
from src.models.student import Student


@pytest.fixture
def temp_db():
    """Create temporary database for testing"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.db', delete=False) as f:
        db_path = f.name
    
    # Initialize database schema
    import sqlite3
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE students (
            nis TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            num_encodings INTEGER DEFAULT 0
        )
    """)
    
    conn.commit()
    conn.close()
    
    yield db_path
    
    # Cleanup
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture
def temp_encodings():
    """Create temporary encodings file for testing"""
    with tempfile.NamedTemporaryFile(mode='wb', suffix='.pkl', delete=False) as f:
        encodings_path = f.name
    
    yield encodings_path
    
    # Cleanup
    if os.path.exists(encodings_path):
        os.remove(encodings_path)


def test_complete_registration_workflow(temp_db, temp_encodings):
    """
    Test complete registration workflow from UI to database
    
    This integration test verifies:
    1. Student data validation
    2. Image capture simulation
    3. Encoding generation
    4. Database persistence
    5. Encoding file persistence
    """
    # Setup repositories with temp paths
    student_repo = StudentRepository(db_path=temp_db)
    encoding_repo = EncodingRepository(encodings_path=temp_encodings)
    
    # Test data
    test_name = "John Doe"
    test_nis = "12345"
    test_class = "10A"
    
    # Simulate captured images (3x3 RGB arrays for testing)
    mock_images = [np.random.rand(100, 100, 3) for _ in range(10)]
    
    # Simulate face encodings (128-dimensional vectors)
    mock_encodings = [np.random.rand(128) for _ in range(10)]
    
    # Mock the registration service methods
    with patch('src.ui.registration_ui.RegistrationService') as MockRegService:
        mock_service = MockRegService.return_value
        
        # Setup validation to pass
        mock_service.validate_student_data.return_value = (True, "")
        
        # Setup capture to return mock images
        mock_service.capture_images.return_value = (mock_images, "")
        
        # Setup encoding generation to return mock encodings
        mock_service.generate_encodings.return_value = (mock_encodings, "")
        
        # Setup save to use real repositories
        def real_save(student, encodings):
            try:
                student_repo.create(student)
                encoding_repo.save(student.nis, encodings)
                return True, ""
            except Exception as e:
                return False, str(e)
        
        mock_service.save_student_data.side_effect = real_save
        
        # Mock camera manager
        mock_service.camera_manager = Mock()
        mock_service.camera_manager.is_initialized.return_value = False
        mock_service.camera_manager.initialize.return_value = True
        
        # Create UI with mocked Tkinter root
        with patch('src.ui.registration_ui.tk.Tk') as MockTk:
            mock_root = MagicMock()
            MockTk.return_value = mock_root
            
            # Create UI instance
            ui = RegistrationUI()
            
            # Override repositories to use temp paths
            ui.student_repo = student_repo
            ui.encoding_repo = encoding_repo
            ui.registration_service.student_repo = student_repo
            ui.registration_service.encoding_repo = encoding_repo
            
            # Simulate user input
            ui.name_entry = Mock()
            ui.name_entry.get.return_value = test_name
            
            ui.nis_entry = Mock()
            ui.nis_entry.get.return_value = test_nis
            
            ui.class_entry = Mock()
            ui.class_entry.get.return_value = test_class
            
            # Simulate capture process
            ui.captured_images = mock_images
            ui.captured_encodings = mock_encodings
            
            # Call register student (this should persist to database)
            ui._register_student()
    
    # Verify student was saved to database
    saved_student = student_repo.get_by_nis(test_nis)
    assert saved_student is not None
    assert saved_student.name == test_name
    assert saved_student.nis == test_nis
    assert saved_student.class_name == test_class
    assert saved_student.num_encodings == len(mock_encodings)
    
    # Verify encodings were saved
    saved_encodings = encoding_repo.get(test_nis)
    assert saved_encodings is not None
    assert len(saved_encodings) == len(mock_encodings)
    
    # Verify encoding values match
    for i, encoding in enumerate(saved_encodings):
        assert np.array_equal(encoding, mock_encodings[i])


def test_registration_validation_failure(temp_db, temp_encodings):
    """Test that registration fails with invalid input"""
    student_repo = StudentRepository(db_path=temp_db)
    encoding_repo = EncodingRepository(encodings_path=temp_encodings)
    
    with patch('src.ui.registration_ui.RegistrationService') as MockRegService:
        mock_service = MockRegService.return_value
        
        # Setup validation to fail for duplicate NIS
        mock_service.validate_student_data.return_value = (False, "Student with NIS 12345 already exists")
        
        with patch('src.ui.registration_ui.tk.Tk') as MockTk:
            mock_root = MagicMock()
            MockTk.return_value = mock_root
            
            ui = RegistrationUI()
            ui.student_repo = student_repo
            ui.encoding_repo = encoding_repo
            
            # Simulate valid input but duplicate NIS
            ui.name_entry = Mock()
            ui.name_entry.get.return_value = "John Doe"
            
            ui.nis_entry = Mock()
            ui.nis_entry.get.return_value = "12345"
            
            ui.class_entry = Mock()
            ui.class_entry.get.return_value = "10A"
            
            # Mock messagebox to capture error
            with patch('src.ui.registration_ui.messagebox') as mock_msgbox:
                ui._start_capture()
                
                # Verify error was shown
                mock_msgbox.showerror.assert_called_once()
                call_args = mock_msgbox.showerror.call_args[0]
                # Check that error message contains validation error
                assert "Validation Error" in call_args[0] or "already exists" in call_args[1]
    
    # Verify no student was saved
    all_students = student_repo.get_all()
    assert len(all_students) == 0


def test_student_update_workflow(temp_db, temp_encodings):
    """Test updating an existing student"""
    student_repo = StudentRepository(db_path=temp_db)
    
    # Create initial student
    initial_student = Student(
        nis="12345",
        name="John Doe",
        class_name="10A",
        num_encodings=10
    )
    student_repo.create(initial_student)
    
    # Verify initial state
    saved = student_repo.get_by_nis("12345")
    assert saved.name == "John Doe"
    assert saved.class_name == "10A"
    
    # Update student
    saved.name = "Jane Doe"
    saved.class_name = "10B"
    success = student_repo.update(saved)
    
    assert success is True
    
    # Verify update
    updated = student_repo.get_by_nis("12345")
    assert updated.name == "Jane Doe"
    assert updated.class_name == "10B"
    assert updated.num_encodings == 10  # Should remain unchanged


def test_student_deletion_workflow(temp_db, temp_encodings):
    """Test deleting a student and their encodings"""
    student_repo = StudentRepository(db_path=temp_db)
    encoding_repo = EncodingRepository(encodings_path=temp_encodings)
    
    # Create student
    student = Student(
        nis="12345",
        name="John Doe",
        class_name="10A",
        num_encodings=10
    )
    student_repo.create(student)
    
    # Create encodings
    mock_encodings = [np.random.rand(128) for _ in range(10)]
    encoding_repo.save("12345", mock_encodings)
    
    # Verify student and encodings exist
    assert student_repo.get_by_nis("12345") is not None
    assert encoding_repo.get("12345") is not None
    
    # Delete student
    success = student_repo.delete("12345")
    assert success is True
    
    # Delete encodings
    success = encoding_repo.delete("12345")
    assert success is True
    
    # Verify deletion
    assert student_repo.get_by_nis("12345") is None
    assert encoding_repo.get("12345") is None


def test_student_list_refresh(temp_db, temp_encodings):
    """Test that student list displays all registered students"""
    student_repo = StudentRepository(db_path=temp_db)
    
    # Create multiple students
    students = [
        Student(nis="001", name="Alice", class_name="10A", num_encodings=10),
        Student(nis="002", name="Bob", class_name="10B", num_encodings=10),
        Student(nis="003", name="Charlie", class_name="11A", num_encodings=10),
    ]
    
    for student in students:
        student_repo.create(student)
    
    # Retrieve all students
    all_students = student_repo.get_all()
    
    # Verify all students are present
    assert len(all_students) == 3
    
    # Verify students are sorted by name
    names = [s.name for s in all_students]
    assert names == sorted(names)
    
    # Verify all required fields are present
    for student in all_students:
        assert student.nis is not None
        assert student.name is not None
        assert student.class_name is not None
        assert student.num_encodings >= 0
