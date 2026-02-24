"""Property test for student list completeness

Feature: face-attendance-system, Property 27: Student list completeness
Validates: Requirements 9.1
"""

import pytest
import tempfile
import os
from hypothesis import given, strategies as st, settings
from datetime import datetime
import sqlite3

from src.repositories.student_repository import StudentRepository
from src.models.student import Student


@st.composite
def student_strategy(draw):
    """Generate random valid student data"""
    # Generate simple name
    name_parts = draw(st.lists(st.sampled_from(['Alice', 'Bob', 'Charlie', 'David', 'Eve', 'Frank']), min_size=1, max_size=2))
    name = ' '.join(name_parts)
    
    # Generate NIS with digits only
    nis = str(draw(st.integers(min_value=1000, max_value=999999)))
    
    # Generate class name from common patterns
    class_name = draw(st.sampled_from(['10A', '10B', '10C', '11A', '11B', '11C', '12A', '12B', '12C']))
    
    # Generate number of encodings
    num_encodings = draw(st.integers(min_value=1, max_value=20))
    
    return Student(
        nis=nis,
        name=name,
        class_name=class_name,
        registered_date=datetime.now(),
        num_encodings=num_encodings
    )


@pytest.fixture
def temp_db():
    """Create temporary database for testing"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.db', delete=False) as f:
        db_path = f.name
    
    # Initialize database schema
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


from hypothesis import settings

@given(students=st.lists(student_strategy(), min_size=0, max_size=10, unique_by=lambda s: s.nis))
@settings(max_examples=50, deadline=None)
def test_student_list_completeness(students):
    """
    Feature: face-attendance-system, Property 27: Student list completeness
    Validates: Requirements 9.1
    
    Property: For any set of registered students in the database, 
    the Registration Module should display all students with complete 
    information (NIS, name, class)
    
    This test verifies that:
    1. All registered students are returned by get_all()
    2. Each student has complete information (NIS, name, class)
    3. No students are missing from the list
    4. No duplicate students appear in the list
    """
    # Create temporary database file for this test run
    with tempfile.NamedTemporaryFile(mode='w', suffix='.db', delete=False) as f:
        db_path = f.name
    
    try:
        # Initialize database schema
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
        
        repo = StudentRepository(db_path=db_path)
        
        # Store all students in database
        for student in students:
            try:
                repo.create(student)
            except ValueError:
                # Skip if student already exists (duplicate NIS)
                pass
        
        # Retrieve all students
        retrieved_students = repo.get_all()
        
        # Property 1: Number of retrieved students should match number stored
        # (accounting for any duplicates that were skipped)
        unique_nis = set(s.nis for s in students)
        assert len(retrieved_students) == len(unique_nis), \
            f"Expected {len(unique_nis)} students, but got {len(retrieved_students)}"
        
        # Property 2: All students should have complete information
        for student in retrieved_students:
            assert student.nis is not None and student.nis != "", \
                "Student NIS should not be empty"
            assert student.name is not None and student.name != "", \
                "Student name should not be empty"
            assert student.class_name is not None and student.class_name != "", \
                "Student class should not be empty"
            assert student.num_encodings >= 0, \
                "Number of encodings should be non-negative"
            assert student.registered_date is not None, \
                "Registered date should not be None"
        
        # Property 3: All stored students should be in the retrieved list
        retrieved_nis_set = set(s.nis for s in retrieved_students)
        for student in students:
            assert student.nis in retrieved_nis_set, \
                f"Student with NIS {student.nis} was stored but not retrieved"
        
        # Property 4: No duplicate students in the list
        retrieved_nis_list = [s.nis for s in retrieved_students]
        assert len(retrieved_nis_list) == len(set(retrieved_nis_list)), \
            "Student list contains duplicates"
        
        # Property 5: Retrieved student data should match stored data
        for student in students:
            retrieved = next((s for s in retrieved_students if s.nis == student.nis), None)
            if retrieved:
                assert retrieved.name == student.name, \
                    f"Name mismatch for NIS {student.nis}"
                assert retrieved.class_name == student.class_name, \
                    f"Class mismatch for NIS {student.nis}"
                assert retrieved.num_encodings == student.num_encodings, \
                    f"Encoding count mismatch for NIS {student.nis}"
    
    finally:
        # Cleanup
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except:
                pass  # Ignore cleanup errors


def test_empty_student_list(temp_db):
    """Test that empty database returns empty list"""
    repo = StudentRepository(db_path=temp_db)
    
    students = repo.get_all()
    
    assert students == [], "Empty database should return empty list"


def test_single_student_list(temp_db):
    """Test that single student is returned correctly"""
    repo = StudentRepository(db_path=temp_db)
    
    student = Student(
        nis="12345",
        name="John Doe",
        class_name="10A",
        num_encodings=10
    )
    
    repo.create(student)
    
    students = repo.get_all()
    
    assert len(students) == 1, "Should return exactly one student"
    assert students[0].nis == "12345"
    assert students[0].name == "John Doe"
    assert students[0].class_name == "10A"
    assert students[0].num_encodings == 10


def test_student_list_ordering(temp_db):
    """Test that students are returned in consistent order (by name)"""
    repo = StudentRepository(db_path=temp_db)
    
    students = [
        Student(nis="003", name="Charlie", class_name="10A", num_encodings=10),
        Student(nis="001", name="Alice", class_name="10B", num_encodings=10),
        Student(nis="002", name="Bob", class_name="10C", num_encodings=10),
    ]
    
    for student in students:
        repo.create(student)
    
    retrieved = repo.get_all()
    
    # Verify students are ordered by name
    names = [s.name for s in retrieved]
    assert names == sorted(names), "Students should be ordered by name"
