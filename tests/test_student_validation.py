"""Property-based tests for student data validation

Feature: face-attendance-system, Property 1: Student data validation
Validates: Requirements 1.1
"""
import pytest
from hypothesis import given, strategies as st, settings

from src.models.student import Student


# Custom Hypothesis strategies for generating test data

@st.composite
def valid_nis_strategy(draw):
    """Generate valid NIS (student ID) - non-empty string with at least 3 characters"""
    length = draw(st.integers(min_value=3, max_value=15))
    # Generate alphanumeric student ID
    chars = draw(st.lists(
        st.sampled_from('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
        min_size=length,
        max_size=length
    ))
    return ''.join(chars)


@st.composite
def valid_name_strategy(draw):
    """Generate valid student name - non-empty string with at least 2 characters"""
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
    """Generate valid class name - non-empty string"""
    # Generate class names like "10A", "11B", "12C"
    grade = draw(st.integers(min_value=10, max_value=12))
    section = draw(st.sampled_from(['A', 'B', 'C', 'D', 'E']))
    return f"{grade}{section}"


@st.composite
def invalid_nis_strategy(draw):
    """Generate invalid NIS - empty or whitespace-only"""
    choice = draw(st.integers(min_value=0, max_value=1))
    if choice == 0:
        return ""  # Empty string
    else:
        # Whitespace only
        length = draw(st.integers(min_value=1, max_value=5))
        return " " * length


@st.composite
def invalid_name_strategy(draw):
    """Generate invalid name - empty or whitespace-only"""
    choice = draw(st.integers(min_value=0, max_value=1))
    if choice == 0:
        return ""  # Empty string
    else:
        # Whitespace only
        length = draw(st.integers(min_value=1, max_value=5))
        return " " * length


@st.composite
def invalid_class_name_strategy(draw):
    """Generate invalid class name - empty or whitespace-only"""
    choice = draw(st.integers(min_value=0, max_value=1))
    if choice == 0:
        return ""  # Empty string
    else:
        # Whitespace only
        length = draw(st.integers(min_value=1, max_value=5))
        return " " * length


class TestStudentDataValidation:
    """Test suite for Property 1: Student data validation
    
    Property: For any student registration input (name, NIS, class), the 
    Registration Module should accept valid data and reject invalid data 
    (empty strings, invalid formats).
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        name=valid_name_strategy(),
        nis=valid_nis_strategy(),
        class_name=valid_class_name_strategy()
    )
    def test_valid_student_data_is_accepted(self, name, nis, class_name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that valid student data is accepted by the Student model.
        
        For any valid student data (non-empty name, NIS, class):
        1. Create a Student object with valid inputs
        2. Verify no exception is raised (data is accepted)
        3. Verify all fields are set correctly
        """
        # Act - Create student with valid data (should not raise exception)
        student = Student(
            nis=nis,
            name=name,
            class_name=class_name,
            num_encodings=0
        )
        
        # Assert - Student should be created successfully (validation passed)
        assert student.nis == nis, "NIS should be set correctly"
        assert student.name == name, "Name should be set correctly"
        assert student.class_name == class_name, "Class name should be set correctly"
    
    @settings(max_examples=100, deadline=None)
    @given(
        name=invalid_name_strategy(),
        nis=valid_nis_strategy(),
        class_name=valid_class_name_strategy()
    )
    def test_invalid_name_is_rejected(self, name, nis, class_name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that invalid names are rejected by the Student model.
        
        For any invalid name (empty, whitespace-only, or too short):
        1. Attempt to create Student with invalid name
        2. Verify ValueError is raised (data is rejected)
        3. Verify appropriate error message is returned
        """
        # Act & Assert - Creating student with invalid name should raise ValueError
        with pytest.raises(ValueError) as exc_info:
            Student(
                nis=nis,
                name=name,
                class_name=class_name,
                num_encodings=0
            )
        
        # Assert - Error message should mention name
        error_message = str(exc_info.value)
        assert "name" in error_message.lower(), \
            f"Error message should mention 'name', got: {error_message}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        name=valid_name_strategy(),
        nis=invalid_nis_strategy(),
        class_name=valid_class_name_strategy()
    )
    def test_invalid_nis_is_rejected(self, name, nis, class_name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that invalid NIS values are rejected by the Student model.
        
        For any invalid NIS (empty, whitespace-only, or too short):
        1. Attempt to create Student with invalid NIS
        2. Verify ValueError is raised (data is rejected)
        3. Verify appropriate error message is returned
        """
        # Act & Assert - Creating student with invalid NIS should raise ValueError
        with pytest.raises(ValueError) as exc_info:
            Student(
                nis=nis,
                name=name,
                class_name=class_name,
                num_encodings=0
            )
        
        # Assert - Error message should mention NIS
        error_message = str(exc_info.value)
        assert "nis" in error_message.lower(), \
            f"Error message should mention 'NIS', got: {error_message}"
    
    @settings(max_examples=100, deadline=None)
    @given(
        name=valid_name_strategy(),
        nis=valid_nis_strategy(),
        class_name=invalid_class_name_strategy()
    )
    def test_invalid_class_name_is_rejected(self, name, nis, class_name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that invalid class names are rejected by the Student model.
        
        For any invalid class name (empty or whitespace-only):
        1. Attempt to create Student with invalid class name
        2. Verify ValueError is raised (data is rejected)
        3. Verify appropriate error message is returned
        """
        # Act & Assert - Creating student with invalid class name should raise ValueError
        with pytest.raises(ValueError) as exc_info:
            Student(
                nis=nis,
                name=name,
                class_name=class_name,
                num_encodings=0
            )
        
        # Assert - Error message should mention class
        error_message = str(exc_info.value)
        assert "class" in error_message.lower(), \
            f"Error message should mention 'class', got: {error_message}"
    

    

    
    @settings(max_examples=50, deadline=None)
    @given(nis=invalid_nis_strategy())
    def test_student_model_rejects_invalid_nis(self, nis):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that the Student model rejects invalid NIS values.
        
        For any invalid NIS:
        1. Attempt to create a Student object with invalid NIS
        2. Verify ValueError is raised
        """
        # Act & Assert - Creating student with invalid NIS should raise ValueError
        with pytest.raises(ValueError, match="NIS cannot be empty"):
            Student(
                nis=nis,
                name="Valid Name",
                class_name="10A",
                num_encodings=0
            )
    
    @settings(max_examples=50, deadline=None)
    @given(name=invalid_name_strategy())
    def test_student_model_rejects_invalid_name(self, name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that the Student model rejects invalid names.
        
        For any invalid name:
        1. Attempt to create a Student object with invalid name
        2. Verify ValueError is raised
        """
        # Act & Assert - Creating student with invalid name should raise ValueError
        with pytest.raises(ValueError, match="Name cannot be empty"):
            Student(
                nis="12345",
                name=name,
                class_name="10A",
                num_encodings=0
            )
    
    @settings(max_examples=50, deadline=None)
    @given(class_name=invalid_class_name_strategy())
    def test_student_model_rejects_invalid_class_name(self, class_name):
        """
        Feature: face-attendance-system, Property 1: Student data validation
        Validates: Requirements 1.1
        
        Test that the Student model rejects invalid class names.
        
        For any invalid class name:
        1. Attempt to create a Student object with invalid class name
        2. Verify ValueError is raised
        """
        # Act & Assert - Creating student with invalid class name should raise ValueError
        with pytest.raises(ValueError, match="Class name cannot be empty"):
            Student(
                nis="12345",
                name="Valid Name",
                class_name=class_name,
                num_encodings=0
            )
