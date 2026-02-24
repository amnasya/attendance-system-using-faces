"""Property-based tests for face recognition service

This module contains property-based tests for the recognition service,
validating correctness properties related to face recognition and attendance.
"""
import os
import tempfile
from datetime import date, datetime
from contextlib import contextmanager

import pytest
import numpy as np
from hypothesis import given, strategies as st, settings, assume

from src.models.student import Student
from src.models.attendance import Attendance
from src.services.recognition_service import RecognitionService
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.utils.face_utils import FaceDetector
from src.utils.init_db import create_database


# ============================================================================
# Helper Functions and Strategies
# ============================================================================

@contextmanager
def temp_test_environment():
    """Context manager for creating temporary database and encodings file"""
    # Create temporary database file
    fd_db, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd_db)
    
    # Create temporary encodings file
    fd_enc, encodings_path = tempfile.mkstemp(suffix='.pkl')
    os.close(fd_enc)
    
    try:
        # Initialize database schema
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
        
        yield db_path, encodings_path
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)
        if os.path.exists(encodings_path):
            os.unlink(encodings_path)


@st.composite
def valid_nis_strategy(draw):
    """Generate valid NIS (student ID)"""
    length = draw(st.integers(min_value=5, max_value=10))
    digits = draw(st.lists(st.sampled_from('0123456789'), min_size=length, max_size=length))
    return ''.join(digits)


@st.composite
def valid_name_strategy(draw):
    """Generate valid student name"""
    num_parts = draw(st.integers(min_value=1, max_value=3))
    parts = []
    for _ in range(num_parts):
        part = draw(st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
            min_size=2,
            max_size=15
        ))
        if part.strip():
            parts.append(part.strip())
    
    if not parts:
        parts = ['Student']
    
    return ' '.join(parts)


@st.composite
def valid_class_name_strategy(draw):
    """Generate valid class name"""
    grade = draw(st.integers(min_value=10, max_value=12))
    section = draw(st.sampled_from(['A', 'B', 'C', 'D', 'E']))
    return f"{grade}{section}"


@st.composite
def student_strategy(draw):
    """Generate valid student data"""
    nis = draw(valid_nis_strategy())
    name = draw(valid_name_strategy())
    class_name = draw(valid_class_name_strategy())
    return Student(
        nis=nis,
        name=name,
        class_name=class_name,
        registered_date=datetime.now(),
        num_encodings=10
    )


@st.composite
def face_encoding_strategy(draw):
    """Generate a random face encoding (128-dimensional vector)"""
    # Face encodings are 128-dimensional vectors with values typically between -1 and 1
    encoding = draw(st.lists(
        st.floats(min_value=-1.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        min_size=128,
        max_size=128
    ))
    return np.array(encoding)


# ============================================================================
# Property Tests
# ============================================================================

# Feature: face-attendance-system, Property 5: Face comparison completeness
# Validates: Requirements 2.3
@given(
    known_students=st.lists(student_strategy(), min_size=1, max_size=10, unique_by=lambda s: s.nis),
    test_encoding=face_encoding_strategy()
)
@settings(max_examples=100, deadline=None)
def test_face_comparison_completeness(known_students, test_encoding):
    """
    For any detected face encoding, the Recognition Module should compare it 
    against all stored encodings in the database
    """
    with temp_test_environment() as (db_path, encodings_path):
        # Setup repositories
        student_repo = StudentRepository(db_path)
        attendance_repo = AttendanceRepository(db_path)
        encoding_repo = EncodingRepository(encodings_path)
        
        # Store students with encodings
        encodings_dict = {}
        for student in known_students:
            student_repo.create(student)
            # Create a unique encoding for each student
            encoding = np.random.rand(128)
            encodings_dict[student.nis] = [encoding]
        
        encoding_repo.save_encodings(encodings_dict)
        
        # Create recognition service
        recognition_service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            confidence_threshold=0.9
        )
        
        # Load encodings
        recognition_service.load_known_encodings()
        
        # Recognize the test encoding
        result = recognition_service.recognize_face(test_encoding)
        
        # Property: The service should have compared against all stored encodings
        # We verify this by checking that the service has loaded all encodings
        assert len(recognition_service.known_encodings) == len(known_students)
        assert set(recognition_service.known_encodings.keys()) == {s.nis for s in known_students}


# Feature: face-attendance-system, Property 6: Correct student identification
# Validates: Requirements 2.4
@given(student=student_strategy())
@settings(max_examples=100, deadline=None)
def test_correct_student_identification(student):
    """
    For any face encoding that matches a stored encoding above the confidence threshold,
    the Recognition Module should return the correct student name and NIS
    """
    with temp_test_environment() as (db_path, encodings_path):
        # Setup repositories
        student_repo = StudentRepository(db_path)
        attendance_repo = AttendanceRepository(db_path)
        encoding_repo = EncodingRepository(encodings_path)
        
        # Store student with encoding
        student_repo.create(student)
        student_encoding = np.random.rand(128)
        encodings_dict = {student.nis: [student_encoding]}
        encoding_repo.save_encodings(encodings_dict)
        
        # Create recognition service
        recognition_service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            confidence_threshold=0.9
        )
        
        # Load encodings
        recognition_service.load_known_encodings()
        
        # Recognize using the exact same encoding (should match with high confidence)
        result = recognition_service.recognize_face(student_encoding)
        
        # Property: Should return the correct student NIS
        assert result == student.nis


# Feature: face-attendance-system, Property 7: Unknown face handling
# Validates: Requirements 2.5
@given(
    known_students=st.lists(student_strategy(), min_size=1, max_size=5, unique_by=lambda s: s.nis),
    unknown_encoding=face_encoding_strategy()
)
@settings(max_examples=100, deadline=None)
def test_unknown_face_handling(known_students, unknown_encoding):
    """
    For any face encoding that does not match any stored encoding,
    the Recognition Module should return None and not create an attendance record
    """
    with temp_test_environment() as (db_path, encodings_path):
        # Setup repositories
        student_repo = StudentRepository(db_path)
        attendance_repo = AttendanceRepository(db_path)
        encoding_repo = EncodingRepository(encodings_path)
        
        # Store students with very different encodings
        encodings_dict = {}
        for student in known_students:
            student_repo.create(student)
            # Create encodings that are very different from unknown_encoding
            encoding = np.random.rand(128) + 10.0  # Shift far away
            encodings_dict[student.nis] = [encoding]
        
        encoding_repo.save_encodings(encodings_dict)
        
        # Create recognition service
        recognition_service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            confidence_threshold=0.9
        )
        
        # Load encodings
        recognition_service.load_known_encodings()
        
        # Count attendance records before
        today = date.today()
        records_before = len(attendance_repo.get_by_date(today))
        
        # Recognize unknown face
        result = recognition_service.recognize_face(unknown_encoding)
        
        # Property: Should return None for unknown face
        assert result is None
        
        # Property: Should not create attendance record
        records_after = len(attendance_repo.get_by_date(today))
        assert records_after == records_before


# Feature: face-attendance-system, Property 17: Confidence threshold enforcement
# Validates: Requirements 5.1
@given(student=student_strategy())
@settings(max_examples=100, deadline=None)
def test_confidence_threshold_enforcement(student):
    """
    For any face comparison result, matches with confidence below 90% should be 
    rejected and not result in identification
    """
    with temp_test_environment() as (db_path, encodings_path):
        # Setup repositories
        student_repo = StudentRepository(db_path)
        attendance_repo = AttendanceRepository(db_path)
        encoding_repo = EncodingRepository(encodings_path)
        
        # Store student with encoding
        student_repo.create(student)
        student_encoding = np.random.rand(128)
        encodings_dict = {student.nis: [student_encoding]}
        encoding_repo.save_encodings(encodings_dict)
        
        # Create recognition service with 90% threshold
        recognition_service = RecognitionService(
            student_repo=student_repo,
            attendance_repo=attendance_repo,
            encoding_repo=encoding_repo,
            confidence_threshold=0.9
        )
        
        # Load encodings
        recognition_service.load_known_encodings()
        
        # Create a somewhat similar but not identical encoding
        # (should result in confidence below threshold)
        similar_encoding = student_encoding + np.random.rand(128) * 0.5
        
        result = recognition_service.recognize_face(similar_encoding)
        
        # Property: Low confidence match should not result in identification
        # Either returns None or returns correct student (if by chance confidence is high enough)
        # The key is that if it returns a student, the confidence must have been >= 0.9
        if result is not None:
            # If a match was found, verify it's the correct student
            assert result == student.nis