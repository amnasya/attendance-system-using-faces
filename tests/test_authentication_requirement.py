"""Property-based tests for authentication requirement"""
import pytest
from hypothesis import given, strategies as st, settings
import tempfile
import os
import sqlite3

from src.services.auth_service import AuthService
from src.repositories.user_repository import UserRepository
from src.models.user import User


# Feature: face-attendance-system, Property 22: Authentication requirement
# Validates: Requirements 7.2


@st.composite
def valid_credentials(draw):
    """Generate valid username and password"""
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


@given(credentials=valid_credentials())
@settings(max_examples=100, deadline=None)
def test_unauthenticated_access_rejected(credentials):
    """
    Property 22: Authentication requirement
    For any unauthenticated access attempt (invalid or missing session token),
    the system should reject the request
    
    Validates: Requirements 7.2
    """
    username, password, role = credentials
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register a user
        auth_service.register_user(username, password, role)
        
        # Test 1: Invalid session token should be rejected
        invalid_token = "invalid_token_12345"
        session = auth_service.validate_session(invalid_token)
        assert session is None, "Invalid session token should be rejected"
        
        # Test 2: Empty session token should be rejected
        empty_session = auth_service.validate_session("")
        assert empty_session is None, "Empty session token should be rejected"
        
        # Test 3: Role check with invalid token should fail
        has_permission = auth_service.check_permission(invalid_token, "teacher")
        assert has_permission is False, "Permission check with invalid token should fail"
        
        # Test 4: Get role with invalid token should return None
        role_result = auth_service.get_user_role(invalid_token)
        assert role_result is None, "Get role with invalid token should return None"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(credentials=valid_credentials())
@settings(max_examples=100, deadline=None)
def test_authenticated_access_granted(credentials):
    """
    Property 22: Authentication requirement (positive case)
    For any authenticated access attempt (valid session token),
    the system should grant access
    
    Validates: Requirements 7.2
    """
    username, password, role = credentials
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register and login user
        auth_service.register_user(username, password, role)
        session_token = auth_service.login(username, password)
        
        assert session_token is not None, "Login should succeed with valid credentials"
        
        # Test 1: Valid session token should be accepted
        session = auth_service.validate_session(session_token)
        assert session is not None, "Valid session token should be accepted"
        assert session['username'] == username, "Session should contain correct username"
        assert session['role'] == role, "Session should contain correct role"
        
        # Test 2: Get role with valid token should return role
        role_result = auth_service.get_user_role(session_token)
        assert role_result == role, "Get role with valid token should return correct role"
        
        # Test 3: Permission check with valid token should work
        has_permission = auth_service.check_permission(session_token, role)
        assert has_permission is True, "Permission check with valid token should succeed"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(credentials=valid_credentials())
@settings(max_examples=100, deadline=None)
def test_logout_invalidates_session(credentials):
    """
    Property 22: Authentication requirement (logout)
    For any valid session, after logout the session should be invalidated
    and subsequent access attempts should be rejected
    
    Validates: Requirements 7.2
    """
    username, password, role = credentials
    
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
        
        # Verify session is valid before logout
        session_before = auth_service.validate_session(session_token)
        assert session_before is not None, "Session should be valid before logout"
        
        # Logout
        logout_success = auth_service.logout(session_token)
        assert logout_success is True, "Logout should succeed"
        
        # Verify session is invalid after logout
        session_after = auth_service.validate_session(session_token)
        assert session_after is None, "Session should be invalid after logout"
        
        # Verify permission check fails after logout
        has_permission = auth_service.check_permission(session_token, role)
        assert has_permission is False, "Permission check should fail after logout"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(credentials=valid_credentials())
@settings(max_examples=100, deadline=None)
def test_wrong_password_rejected(credentials):
    """
    Property 22: Authentication requirement (wrong password)
    For any user, login with wrong password should be rejected
    
    Validates: Requirements 7.2
    """
    username, password, role = credentials
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Register user
        auth_service.register_user(username, password, role)
        
        # Try to login with wrong password
        wrong_password = password + "_wrong"
        session_token = auth_service.login(username, wrong_password)
        
        assert session_token is None, "Login with wrong password should be rejected"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass


@given(credentials=valid_credentials())
@settings(max_examples=100, deadline=None)
def test_nonexistent_user_rejected(credentials):
    """
    Property 22: Authentication requirement (nonexistent user)
    For any nonexistent username, login should be rejected
    
    Validates: Requirements 7.2
    """
    username, password, role = credentials
    
    # Create temp database
    temp_db = create_temp_db()
    
    try:
        # Create auth service with temp database
        user_repo = UserRepository(db_path=temp_db)
        auth_service = AuthService(user_repository=user_repo)
        
        # Try to login without registering
        session_token = auth_service.login(username, password)
        
        assert session_token is None, "Login with nonexistent user should be rejected"
    
    finally:
        # Cleanup
        try:
            os.unlink(temp_db)
        except:
            pass
