"""Property-based tests for student data persistence

Feature: face-attendance-system, Property 4: Student data persistence round-trip
Validates: Requirements 1.4
"""
import os
import tempfile
import sqlite3
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings

from src.models.student import Student
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.init_db import create_database


# Custom Hypothesis strategies for generating valid student data

@st.composite
def valid_nis_strategy(draw):
    """Generate valid NIS (student ID) - non-empty numeric string"""
    # Generate 5-10 digit student ID
    length = draw(st.integers(min_value=5, max_value=10))
    digits = draw(st.lists(st.sampled_from('0123456789'), min_size=length, max_size=length))
    return ''.join(digits)


@st.composite
def valid_name_strategy(draw):
    """Generate valid student name - non-empty alphabetic string with spaces"""
    # Generate realistic names with 1-3 parts (first, middle, last)
    num_parts = draw(st.integers(min_value=1, max_value=3))
    parts = []
    for _ in range(num_parts):
        part = draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
            min_size=2,
            max_size=15
        ))
        if part.strip():  # Only add non-empty parts
            parts.append(part.strip())
    
    if not parts:  # Fallback if all parts were empty
        parts = ['Student']
    
    return ' '.join(parts)


@st.composite
def valid_class_name_strategy(draw):
    """Generate valid class name"""
    # Generate class names like "10A", "11B", "12C"
    grade = draw(st.integers(min_value=10, max_value=12))
    section = draw(st.sampled_from(['A', 'B', 'C', 'D', 'E']))
    return f"{grade}{section}"


@st.composite
def student_strategy(draw):
    """Generate random valid student data
    
    This strategy generates students with valid data that should pass
    all validation rules in the Student model.
    """
    nis = draw(valid_nis_strategy())
    name = draw(valid_name_strategy())
    class_name = draw(valid_class_name_strategy())
    
    # Generate reasonable registered_date (within last year)
    registered_date = draw(st.datetimes(
        min_value=datetime(2023, 1, 1),
        max_value=datetime(2024, 12, 31)
    ))
    
    # Generate reasonable num_encodings (0-20)
    num_encodings = draw(st.integers(min_value=0, max_value=20))
    
    return Student(
        nis=nis,
        name=name,
        class_name=class_name,
        registered_date=registered_date,
        num_encodings=num_encodings
    )


@contextmanager
def temp_database():
    """Context manager for creating a temporary database for testing"""
    # Create temporary database file
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    try:
        # Initialize database schema (suppress output)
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
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


class TestStudentPersistenceRoundTrip:
    """Test suite for Property 4: Student data persistence round-trip
    
    Property: For any student with face encodings, storing the data then 
    retrieving it should return equivalent student information.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(student=student_strategy())
    def test_student_persistence_round_trip(self, student):
        """
        Feature: face-attendance-system, Property 4: Student data persistence round-trip
        Validates: Requirements 1.4
        
        Test that storing a student and then retrieving it returns equivalent data.
        
        For any valid student data:
        1. Create and store the student in the database
        2. Retrieve the student by NIS
        3. Verify all fields match the original student
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Store the student
            create_success = repository.create(student)
            
            # Assert - Creation should succeed
            assert create_success, "Failed to create student record"
            
            # Act - Retrieve the student
            retrieved_student = repository.get_by_nis(student.nis)
            
            # Assert - Student should be found
            assert retrieved_student is not None, f"Student with NIS {student.nis} not found after creation"
            
            # Assert - All fields should match (round-trip property)
            assert retrieved_student.nis == student.nis, "NIS mismatch after round-trip"
            assert retrieved_student.name == student.name, "Name mismatch after round-trip"
            assert retrieved_student.class_name == student.class_name, "Class name mismatch after round-trip"
            assert retrieved_student.num_encodings == student.num_encodings, "Num encodings mismatch after round-trip"
            
            # For datetime, we need to handle potential precision differences
            # SQLite stores timestamps as strings, so we compare up to seconds precision
            original_dt = student.registered_date.replace(microsecond=0)
            retrieved_dt = retrieved_student.registered_date.replace(microsecond=0)
            assert retrieved_dt == original_dt, \
                f"Registered date mismatch after round-trip: {retrieved_dt} != {original_dt}"
    
    @settings(max_examples=100, deadline=None)
    @given(student=student_strategy())
    def test_student_exists_after_creation(self, student):
        """
        Additional property: Student should exist after creation
        
        For any valid student data:
        1. Create and store the student
        2. Check if student exists
        3. Verify exists() returns True
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act
            repository.create(student)
            exists = repository.exists(student.nis)
            
            # Assert
            assert exists, f"Student with NIS {student.nis} should exist after creation"
    
    @settings(max_examples=50, deadline=None)
    @given(student=student_strategy())
    def test_duplicate_nis_raises_error(self, student):
        """
        Additional property: Creating duplicate NIS should raise error
        
        For any valid student data:
        1. Create and store the student
        2. Attempt to create another student with same NIS
        3. Verify ValueError is raised
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Create first student
            repository.create(student)
            
            # Act & Assert - Attempt to create duplicate should raise ValueError
            with pytest.raises(ValueError, match="already exists"):
                repository.create(student)


class TestStudentDeletionCompleteness:
    """Test suite for Property 29: Student deletion completeness
    
    Property: For any student deletion request, the student's data and face 
    encodings should be completely removed and no longer retrievable.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(student=student_strategy())
    def test_student_deletion_completeness(self, student):
        """
        Feature: face-attendance-system, Property 29: Student deletion completeness
        Validates: Requirements 9.3
        
        Test that deleting a student completely removes both database record and face encodings.
        
        For any valid student:
        1. Create and store the student in the database
        2. Create and store face encodings for the student
        3. Delete the student
        4. Verify student record is no longer in database
        5. Verify face encodings are no longer in storage
        """
        # Arrange - Create temporary database and encodings file for this test
        with temp_database() as db_path:
            # Create temporary encodings file
            fd, encodings_path = tempfile.mkstemp(suffix='.pkl')
            os.close(fd)
            
            try:
                student_repository = StudentRepository(db_path=db_path)
                encoding_repository = EncodingRepository(encodings_path=encodings_path)
                
                # Act - Store the student
                create_success = student_repository.create(student)
                assert create_success, "Failed to create student record"
                
                # Act - Store face encodings for the student (generate dummy encodings)
                # Face encodings are 128-dimensional vectors
                dummy_encodings = [np.random.rand(128) for _ in range(student.num_encodings or 1)]
                encoding_save_success = encoding_repository.save(student.nis, dummy_encodings)
                assert encoding_save_success, "Failed to save face encodings"
                
                # Verify student and encodings exist before deletion
                assert student_repository.exists(student.nis), \
                    "Student should exist before deletion"
                assert encoding_repository.exists(student.nis), \
                    "Encodings should exist before deletion"
                
                # Act - Delete the student from database
                delete_success = student_repository.delete(student.nis)
                
                # Assert - Deletion should succeed
                assert delete_success, f"Failed to delete student with NIS {student.nis}"
                
                # Act - Delete the student's encodings
                encoding_delete_success = encoding_repository.delete(student.nis)
                
                # Assert - Encoding deletion should succeed
                assert encoding_delete_success, \
                    f"Failed to delete encodings for student with NIS {student.nis}"
                
                # Assert - Student should no longer exist in database (completeness property)
                assert not student_repository.exists(student.nis), \
                    f"Student with NIS {student.nis} should not exist after deletion"
                
                retrieved_student = student_repository.get_by_nis(student.nis)
                assert retrieved_student is None, \
                    f"Student with NIS {student.nis} should not be retrievable after deletion"
                
                # Assert - Face encodings should no longer exist (completeness property)
                assert not encoding_repository.exists(student.nis), \
                    f"Encodings for student with NIS {student.nis} should not exist after deletion"
                
                retrieved_encodings = encoding_repository.get(student.nis)
                assert retrieved_encodings is None, \
                    f"Encodings for student with NIS {student.nis} should not be retrievable after deletion"
                
            finally:
                # Cleanup encodings file
                if os.path.exists(encodings_path):
                    os.unlink(encodings_path)
    
    @settings(max_examples=50, deadline=None)
    @given(student=student_strategy())
    def test_delete_nonexistent_student_returns_false(self, student):
        """
        Additional property: Deleting non-existent student should return False
        
        For any valid student data:
        1. Attempt to delete a student that doesn't exist
        2. Verify delete() returns False
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Attempt to delete non-existent student
            delete_success = repository.delete(student.nis)
            
            # Assert - Delete should fail (return False)
            assert not delete_success, \
                f"Delete should return False for non-existent student with NIS {student.nis}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        student1=student_strategy(),
        student2=student_strategy()
    )
    def test_deletion_does_not_affect_other_students(self, student1, student2):
        """
        Additional property: Deleting one student should not affect other students
        
        For any two different students:
        1. Create and store both students
        2. Delete the first student
        3. Verify second student still exists and is retrievable
        """
        # Ensure students have different NIS
        if student1.nis == student2.nis:
            student2.nis = student1.nis + "X"
        
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Store both students
            repository.create(student1)
            repository.create(student2)
            
            # Act - Delete first student
            repository.delete(student1.nis)
            
            # Assert - First student should not exist
            assert not repository.exists(student1.nis), \
                f"Student {student1.nis} should not exist after deletion"
            
            # Assert - Second student should still exist
            assert repository.exists(student2.nis), \
                f"Student {student2.nis} should still exist after deleting {student1.nis}"
            
            retrieved_student2 = repository.get_by_nis(student2.nis)
            assert retrieved_student2 is not None, \
                f"Student {student2.nis} should still be retrievable"
            assert retrieved_student2.nis == student2.nis, \
                "Retrieved student should match original"


class TestStudentUpdateRoundTrip:
    """Test suite for Property 28: Student update round-trip
    
    Property: For any student record and valid update data, updating the record 
    then retrieving it should reflect the changes.
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        original_student=student_strategy(),
        new_name=valid_name_strategy(),
        new_class_name=valid_class_name_strategy(),
        new_num_encodings=st.integers(min_value=0, max_value=20)
    )
    def test_student_update_round_trip(self, original_student, new_name, new_class_name, new_num_encodings):
        """
        Feature: face-attendance-system, Property 28: Student update round-trip
        Validates: Requirements 9.2, 9.4
        
        Test that updating a student record and then retrieving it reflects the changes.
        
        For any valid student and valid update data:
        1. Create and store the original student in the database
        2. Update the student's name, class, and num_encodings
        3. Retrieve the student by NIS
        4. Verify all updated fields match the new values
        5. Verify NIS remains unchanged (primary key)
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Store the original student
            create_success = repository.create(original_student)
            assert create_success, "Failed to create original student record"
            
            # Arrange - Create updated student with same NIS but different data
            updated_student = Student(
                nis=original_student.nis,  # NIS should not change (primary key)
                name=new_name,
                class_name=new_class_name,
                registered_date=original_student.registered_date,  # Keep original registration date
                num_encodings=new_num_encodings
            )
            
            # Act - Update the student
            update_success = repository.update(updated_student)
            
            # Assert - Update should succeed
            assert update_success, f"Failed to update student with NIS {original_student.nis}"
            
            # Act - Retrieve the student
            retrieved_student = repository.get_by_nis(original_student.nis)
            
            # Assert - Student should be found
            assert retrieved_student is not None, \
                f"Student with NIS {original_student.nis} not found after update"
            
            # Assert - NIS should remain unchanged (primary key)
            assert retrieved_student.nis == original_student.nis, \
                "NIS should not change during update"
            
            # Assert - Updated fields should match new values (round-trip property)
            assert retrieved_student.name == new_name, \
                f"Name mismatch after update: expected '{new_name}', got '{retrieved_student.name}'"
            assert retrieved_student.class_name == new_class_name, \
                f"Class name mismatch after update: expected '{new_class_name}', got '{retrieved_student.class_name}'"
            assert retrieved_student.num_encodings == new_num_encodings, \
                f"Num encodings mismatch after update: expected {new_num_encodings}, got {retrieved_student.num_encodings}"
            
            # Assert - Registered date should remain unchanged
            original_dt = original_student.registered_date.replace(microsecond=0)
            retrieved_dt = retrieved_student.registered_date.replace(microsecond=0)
            assert retrieved_dt == original_dt, \
                "Registered date should not change during update"
    
    @settings(max_examples=50, deadline=None)
    @given(student=student_strategy())
    def test_update_nonexistent_student_returns_false(self, student):
        """
        Additional property: Updating non-existent student should return False
        
        For any valid student data:
        1. Attempt to update a student that doesn't exist
        2. Verify update() returns False
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Attempt to update non-existent student
            update_success = repository.update(student)
            
            # Assert - Update should fail (return False)
            assert not update_success, \
                f"Update should return False for non-existent student with NIS {student.nis}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        original_student=student_strategy(),
        new_name=valid_name_strategy()
    )
    def test_partial_update_preserves_other_fields(self, original_student, new_name):
        """
        Additional property: Updating only some fields preserves other fields
        
        For any valid student and partial update:
        1. Create and store the original student
        2. Update only the name field
        3. Verify name changed but class_name and num_encodings remain unchanged
        """
        # Arrange - Create temporary database for this test
        with temp_database() as db_path:
            repository = StudentRepository(db_path=db_path)
            
            # Act - Store the original student
            repository.create(original_student)
            
            # Arrange - Create updated student with only name changed
            updated_student = Student(
                nis=original_student.nis,
                name=new_name,
                class_name=original_student.class_name,  # Keep original
                registered_date=original_student.registered_date,
                num_encodings=original_student.num_encodings  # Keep original
            )
            
            # Act - Update the student
            repository.update(updated_student)
            
            # Act - Retrieve the student
            retrieved_student = repository.get_by_nis(original_student.nis)
            
            # Assert - Name should be updated
            assert retrieved_student.name == new_name, "Name should be updated"
            
            # Assert - Other fields should remain unchanged
            assert retrieved_student.class_name == original_student.class_name, \
                "Class name should remain unchanged"
            assert retrieved_student.num_encodings == original_student.num_encodings, \
                "Num encodings should remain unchanged"
