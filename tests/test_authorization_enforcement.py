"""Property-based tests for authorization enforcement"""
import pytest
from hypothesis import given, strategies as st, settings, assume
import tempfile
import os
import sqlite3

from src.services.auth_service import AuthService
from src.repositories.user_repository import UserRepository


# Feature: face-attendance-system, Property 23: Authorization enforcement
# Validates: Requirements 7.3


@st.composite
def user_with_role(draw):
    """Generate username, password, and role"""
    username = draw(st.text(
        min_size=3, 
        max_size=20, 
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), min_codepoint=65, max_codepoint=122)
    ))
    password = draw(st.text(min_size=6, max_size=50))
    role = draw(st.sampled_from(['admin', 'teacher']))
    return username, password, role


def create_temp_db():
    """Create temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database
    conn = sqlite3.connect(path)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()
    
    return path


@given(user_data=user_with_role())
@settings(max_examples=100, deadline=None)
def test_admin_has_full_access(user_data):
    """
    Property 23: Authorization enforcement (admin access)
    For any authenticated admin user, access should be granted to all features
    (both admin and teacher features)
    
    Validates: Requirements 7.3
    """
    username, password, role = user_data
    assume(role == 'admin')  # Only test with admin users
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register and login admin user
        auth_service.register_user(username, password, role)
        session_token = auth_service.login(username, password)
        
        assert session_token is not None, "Admin login should succeed"
        
        # Test 1: Admin should have admin permissions
        has_admin_permission = auth_service.check_permission(session_token, "admin")
        assert has_admin_permission is True, "Admin should have admin permissions"
        
        # Test 2: Admin should have teacher permissions (admin has access to everything)
        has_teacher_permission = auth_service.check_permission(session_token, "teacher")
        assert has_teacher_permission is True, "Admin should have teacher permissions"
        
        # Test 3: Role should be correctly identified as admin
        user_role = auth_service.get_user_role(session_token)
        assert user_role == "admin", "User role should be admin"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(user_data=user_with_role())
@settings(max_examples=100, deadline=None)
def test_teacher_has_limited_access(user_data):
    """
    Property 23: Authorization enforcement (teacher access)
    For any authenticated teacher user, access should be granted only to
    teacher features, not admin features
    
    Validates: Requirements 7.3
    """
    username, password, role = user_data
    assume(role == 'teacher')  # Only test with teacher users
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register and login teacher user
        auth_service.register_user(username, password, role)
        session_token = auth_service.login(username, password)
        
        assert session_token is not None, "Teacher login should succeed"
        
        # Test 1: Teacher should NOT have admin permissions
        has_admin_permission = auth_service.check_permission(session_token, "admin")
        assert has_admin_permission is False, "Teacher should NOT have admin permissions"
        
        # Test 2: Teacher should have teacher permissions
        has_teacher_permission = auth_service.check_permission(session_token, "teacher")
        assert has_teacher_permission is True, "Teacher should have teacher permissions"
        
        # Test 3: Role should be correctly identified as teacher
        user_role = auth_service.get_user_role(session_token)
        assert user_role == "teacher", "User role should be teacher"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(user_data=user_with_role(), required_role=st.sampled_from(['admin', 'teacher']))
@settings(max_examples=100, deadline=None)
def test_role_based_access_control(user_data, required_role):
    """
    Property 23: Authorization enforcement (RBAC)
    For any authenticated user and required role, access should be granted
    only if the user's role matches or exceeds the required role
    (admin > teacher in hierarchy)
    
    Validates: Requirements 7.3
    """
    username, password, user_role = user_data
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register and login user
        auth_service.register_user(username, password, user_role)
        session_token = auth_service.login(username, password)
        
        assert session_token is not None, "Login should succeed"
        
        # Check permission
        has_permission = auth_service.check_permission(session_token, required_role)
        
        # Determine expected result based on role hierarchy
        if user_role == "admin":
            # Admin has access to everything
            expected = True
        elif user_role == "teacher" and required_role == "teacher":
            # Teacher has access to teacher features
            expected = True
        else:
            # Teacher does not have access to admin features
            expected = False
        
        assert has_permission == expected, \
            f"User with role '{user_role}' should {'have' if expected else 'not have'} " \
            f"access to '{required_role}' features"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(user_data=user_with_role())
@settings(max_examples=100, deadline=None)
def test_session_contains_correct_role(user_data):
    """
    Property 23: Authorization enforcement (session integrity)
    For any authenticated user, the session should contain the correct role
    and role should not change during the session
    
    Validates: Requirements 7.3
    """
    username, password, role = user_data
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register and login user
        auth_service.register_user(username, password, role)
        session_token = auth_service.login(username, password)
        
        assert session_token is not None, "Login should succeed"
        
        # Get role multiple times and verify consistency
        role1 = auth_service.get_user_role(session_token)
        role2 = auth_service.get_user_role(session_token)
        role3 = auth_service.get_user_role(session_token)
        
        assert role1 == role, "First role check should return correct role"
        assert role2 == role, "Second role check should return correct role"
        assert role3 == role, "Third role check should return correct role"
        assert role1 == role2 == role3, "Role should be consistent across checks"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(
    admin_data=user_with_role(),
    teacher_data=user_with_role()
)
@settings(max_examples=100, deadline=None)
def test_different_users_different_permissions(admin_data, teacher_data):
    """
    Property 23: Authorization enforcement (user isolation)
    For any two users with different roles, their permissions should be
    correctly isolated (admin session should not grant teacher permissions)
    
    Validates: Requirements 7.3
    """
    admin_username, admin_password, admin_role = admin_data
    teacher_username, teacher_password, teacher_role = teacher_data
    
    # Ensure we have one admin and one teacher
    assume(admin_role == 'admin')
    assume(teacher_role == 'teacher')
    assume(admin_username != teacher_username)  # Different users
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register both users
        auth_service.register_user(admin_username, admin_password, admin_role)
        auth_service.register_user(teacher_username, teacher_password, teacher_role)
        
        # Login both users
        admin_token = auth_service.login(admin_username, admin_password)
        teacher_token = auth_service.login(teacher_username, teacher_password)
        
        assert admin_token is not None, "Admin login should succeed"
        assert teacher_token is not None, "Teacher login should succeed"
        assert admin_token != teacher_token, "Different users should have different tokens"
        
        # Verify admin has admin permissions
        admin_has_admin = auth_service.check_permission(admin_token, "admin")
        assert admin_has_admin is True, "Admin should have admin permissions"
        
        # Verify teacher does NOT have admin permissions
        teacher_has_admin = auth_service.check_permission(teacher_token, "admin")
        assert teacher_has_admin is False, "Teacher should NOT have admin permissions"
        
        # Verify both have teacher permissions (admin has access to everything)
        admin_has_teacher = auth_service.check_permission(admin_token, "teacher")
        teacher_has_teacher = auth_service.check_permission(teacher_token, "teacher")
        assert admin_has_teacher is True, "Admin should have teacher permissions"
        assert teacher_has_teacher is True, "Teacher should have teacher permissions"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass
