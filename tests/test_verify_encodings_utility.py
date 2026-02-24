"""Unit tests for encoding verification utility

Tests the verify_encodings.py utility script functionality
"""
import pytest
import sys
import os
import tempfile
import pickle
import numpy as np
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Mock face_recognition before importing
sys.modules['face_recognition'] = Mock()
sys.modules['cv2'] = Mock()

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models.student import Student
from src.repositories.encoding_repository import EncodingRepository
from src.repositories.student_repository import StudentRepository


class TestEncodingVerifier:
    """Test suite for EncodingVerifier class"""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary database for testing"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.db', delete=False) as f:
            db_path = f.name
        
        # Initialize database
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
    def temp_encodings(self):
        """Create temporary encodings file for testing"""
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.pkl', delete=False) as f:
            encodings_path = f.name
        
        yield encodings_path
        
        # Cleanup
        if os.path.exists(encodings_path):
            os.remove(encodings_path)
    
    def test_verifier_detects_missing_encodings(self, temp_db, temp_encodings):
        """Test that verifier detects students with missing encodings"""
        # Arrange - Create student in database but no encoding
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10
        )
        student_repo.create(student)
        
        # Create empty encodings file
        encoding_repo._save_encodings({})
        
        # Import verifier (need to patch repositories)
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):  # Suppress output
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 0
        assert len(report['missing_encodings']) == 1
        assert report['missing_encodings'][0]['nis'] == "12345"
    
    def test_verifier_detects_valid_encodings(self, temp_db, temp_encodings):
        """Test that verifier correctly identifies valid encodings"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10
        )
        student_repo.create(student)
        
        # Create valid encodings
        encodings = [np.random.rand(128) for _ in range(10)]
        encoding_repo.save("12345", encodings)
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 1
        assert len(report['missing_encodings']) == 0
        assert len(report['corrupted_encodings']) == 0
        assert report['health_percentage'] == 100.0
    
    def test_verifier_detects_corrupted_encodings(self, temp_db, temp_encodings):
        """Test that verifier detects corrupted encoding structures"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10
        )
        student_repo.create(student)
        
        # Create corrupted encodings (wrong shape)
        corrupted_encodings = [np.random.rand(64) for _ in range(10)]  # Wrong shape
        encoding_repo._save_encodings({"12345": corrupted_encodings})
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 0
        assert len(report['corrupted_encodings']) == 1
        assert report['corrupted_encodings'][0]['nis'] == "12345"
    
    def test_verifier_detects_count_mismatches(self, temp_db, temp_encodings):
        """Test that verifier detects count mismatches between DB and file"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10  # DB says 10
        )
        student_repo.create(student)
        
        # Create 12 encodings (mismatch)
        encodings = [np.random.rand(128) for _ in range(12)]
        encoding_repo.save("12345", encodings)
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 1  # Still valid, just mismatched
        assert len(report['mismatched_counts']) == 1
        assert report['mismatched_counts'][0]['db_count'] == 10
        assert report['mismatched_counts'][0]['file_count'] == 12
    
    def test_verifier_detects_orphaned_encodings(self, temp_db, temp_encodings):
        """Test that verifier detects orphaned encodings without student records"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        # Create encoding without student record
        encodings = [np.random.rand(128) for _ in range(10)]
        encoding_repo.save("99999", encodings)
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 0
        assert len(report['orphaned_encodings']) == 1
        assert report['orphaned_encodings'][0]['nis'] == "99999"
    
    def test_verifier_handles_empty_database(self, temp_db, temp_encodings):
        """Test that verifier handles empty database gracefully"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 0
        assert report['valid_encodings'] == 0
        assert report['issues_found'] == 0
    
    def test_verifier_calculates_health_percentage_correctly(self, temp_db, temp_encodings):
        """Test that health percentage is calculated correctly"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        # Create 4 students, 3 with valid encodings
        for i in range(1, 5):
            student = Student(
                nis=f"1234{i}",
                name=f"Student {i}",
                class_name="10A",
                num_encodings=10
            )
            student_repo.create(student)
            
            if i <= 3:  # Only create encodings for first 3
                encodings = [np.random.rand(128) for _ in range(10)]
                encoding_repo.save(f"1234{i}", encodings)
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 4
        assert report['valid_encodings'] == 3
        assert report['health_percentage'] == 75.0
    
    def test_verifier_detects_empty_encoding_list(self, temp_db, temp_encodings):
        """Test that verifier detects empty encoding lists as corrupted"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10
        )
        student_repo.create(student)
        
        # Create empty encoding list
        encoding_repo._save_encodings({"12345": []})
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 0
        assert len(report['corrupted_encodings']) == 1
        assert 'empty' in report['corrupted_encodings'][0]['reason'].lower()
    
    def test_verifier_detects_non_numpy_encodings(self, temp_db, temp_encodings):
        """Test that verifier detects non-numpy array encodings"""
        # Arrange
        student_repo = StudentRepository(db_path=temp_db)
        encoding_repo = EncodingRepository(encodings_path=temp_encodings)
        
        student = Student(
            nis="12345",
            name="Test Student",
            class_name="10A",
            num_encodings=10
        )
        student_repo.create(student)
        
        # Create invalid encodings (not numpy arrays)
        invalid_encodings = [[1, 2, 3] for _ in range(10)]  # Lists instead of arrays
        encoding_repo._save_encodings({"12345": invalid_encodings})
        
        # Import verifier
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        verifier.student_repo = student_repo
        verifier.encoding_repo = encoding_repo
        
        # Act
        with patch('builtins.print'):
            report = verifier.verify_all()
        
        # Assert
        assert report['total_students'] == 1
        assert report['valid_encodings'] == 0
        assert len(report['corrupted_encodings']) == 1


class TestVerifyEncodingsScript:
    """Test suite for verify_encodings.py script functionality"""
    
    def test_script_has_main_function(self):
        """Test that script has main entry point"""
        import verify_encodings
        assert hasattr(verify_encodings, 'main')
        assert callable(verify_encodings.main)
    
    def test_script_has_encoding_verifier_class(self):
        """Test that script defines EncodingVerifier class"""
        import verify_encodings
        assert hasattr(verify_encodings, 'EncodingVerifier')
        assert isinstance(verify_encodings.EncodingVerifier, type)
    
    def test_encoding_verifier_has_required_methods(self):
        """Test that EncodingVerifier has all required methods"""
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        
        # Check required methods exist
        assert hasattr(verifier, 'verify_all')
        assert hasattr(verifier, 'regenerate_encoding')
        assert hasattr(verifier, 'cleanup')
        
        # Check they are callable
        assert callable(verifier.verify_all)
        assert callable(verifier.regenerate_encoding)
        assert callable(verifier.cleanup)
    
    def test_encoding_verifier_initializes_repositories(self):
        """Test that EncodingVerifier initializes required repositories"""
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        
        assert hasattr(verifier, 'encoding_repo')
        assert hasattr(verifier, 'student_repo')
        assert verifier.encoding_repo is not None
        assert verifier.student_repo is not None
    
    def test_encoding_verifier_initializes_statistics(self):
        """Test that EncodingVerifier initializes statistics tracking"""
        from verify_encodings import EncodingVerifier
        
        verifier = EncodingVerifier()
        
        assert hasattr(verifier, 'total_students')
        assert hasattr(verifier, 'valid_encodings')
        assert hasattr(verifier, 'missing_encodings')
        assert hasattr(verifier, 'corrupted_encodings')
        assert hasattr(verifier, 'mismatched_counts')
        assert hasattr(verifier, 'orphaned_encodings')
        
        # Check initial values
        assert verifier.total_students == 0
        assert verifier.valid_encodings == 0
        assert isinstance(verifier.missing_encodings, list)
        assert isinstance(verifier.corrupted_encodings, list)
        assert isinstance(verifier.mismatched_counts, list)
        assert isinstance(verifier.orphaned_encodings, list)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
