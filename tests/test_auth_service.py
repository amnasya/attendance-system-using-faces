"""Unit tests for authentication service"""
import pytest
import tempfile
import os
from datetime import datetime, timedelta

from src.services.auth_service import AuthService
from src.repositories.user_repository import UserRepository
from src.models.user import User


@pytest.fixture
def temp_db():
    """Create temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database
    import sqlite3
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
    
    yield path
    
    # Cleanup
    try:
        os.unlink(path)
    except:
        pass


@pytest.fixture
def auth_service(temp_db):
    """Create auth service with temp database"""
    user_repo = UserRepository(db_path=temp_db)
    return AuthService(user_repository=user_repo)


class TestPasswordHashing:
    """Test password hashing functionality"""
    
    def test_hash_password_creates_valid_hash(self, auth_service):
        """Test that password hashing creates a valid bcrypt hash"""
        password = "test_password_123"
        hashed = auth_service.hash_password(password)
        
        assert hashed is not None
        assert isinstance(hashed, str)
        assert len(hashed) > 0
        assert hashed != password  # Hash should be different from password
        assert hashed.startswith('$2b$')  # bcrypt hash format
    
    def test_verify_password_with_correct_password(self, auth_service):
        """Test password verification with correct password"""
        password = "test_password_123"
        hashed = auth_service.hash_password(password)
        
        result = auth_service.verify_password(password, hashed)
        assert result is True
    
    def test_verify_password_with_wrong_password(self, auth_service):
        """Test password verification with wrong password"""
        password = "test_password_123"
        wrong_password = "wrong_password_456"
        hashed = auth_service.hash_password(password)
        
        result = auth_service.verify_password(wrong_password, hashed)
        assert result is False
    
    def test_same_password_different_hashes(self, auth_service):
        """Test that same password produces different hashes (salt)"""
        password = "test_password_123"
        hash1 = auth_service.hash_password(password)
        hash2 = auth_service.hash_password(password)
        
        assert hash1 != hash2  # Different salts should produce different hashes
        assert auth_service.verify_password(password, hash1)
        assert auth_service.verify_password(password, hash2)


class TestUserRegistration:
    """Test user registration functionality"""
    
    def test_register_valid_admin_user(self, auth_service):
        """Test registering a valid admin user"""
        result = auth_service.register_user("admin1", "password123", "admin")
        assert result is True
    
    def test_register_valid_teacher_user(self, auth_service):
        """Test registering a valid teacher user"""
        result = auth_service.register_user("teacher1", "password123", "teacher")
        assert result is True
    
    def test_register_duplicate_username(self, auth_service):
        """Test that duplicate username registration fails"""
        auth_service.register_user("user1", "password123", "admin")
        result = auth_service.register_user("user1", "different_password", "teacher")
        assert result is False
    
    def test_register_invalid_role(self, auth_service):
        """Test that invalid role registration fails"""
        result = auth_service.register_user("user1", "password123", "invalid_role")
        assert result is False
    
    def test_register_empty_username(self, auth_service):
        """Test that empty username registration fails"""
        result = auth_service.register_user("", "password123", "admin")
        assert result is False
    
    def test_register_empty_password(self, auth_service):
        """Test that empty password registration fails"""
        result = auth_service.register_user("user1", "", "admin")
        assert result is False


class TestLogin:
    """Test login functionality"""
    
    def test_login_with_valid_credentials(self, auth_service):
        """Test login with valid username and password"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0
    
    def test_login_with_wrong_password(self, auth_service):
        """Test login with wrong password"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "wrong_password")
        
        assert token is None
    
    def test_login_with_nonexistent_user(self, auth_service):
        """Test login with nonexistent username"""
        token = auth_service.login("nonexistent", "password123")
        assert token is None
    
    def test_login_creates_session(self, auth_service):
        """Test that login creates a valid session"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        session = auth_service.validate_session(token)
        assert session is not None
        assert session['username'] == "user1"
        assert session['role'] == "admin"
    
    def test_multiple_logins_different_tokens(self, auth_service):
        """Test that multiple logins create different tokens"""
        auth_service.register_user("user1", "password123", "admin")
        token1 = auth_service.login("user1", "password123")
        token2 = auth_service.login("user1", "password123")
        
        assert token1 != token2


class TestSessionManagement:
    """Test session management functionality"""
    
    def test_validate_valid_session(self, auth_service):
        """Test validating a valid session"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        session = auth_service.validate_session(token)
        assert session is not None
        assert 'username' in session
        assert 'role' in session
        assert 'created_at' in session
        assert 'last_activity' in session
    
    def test_validate_invalid_session(self, auth_service):
        """Test validating an invalid session token"""
        session = auth_service.validate_session("invalid_token")
        assert session is None
    
    def test_logout_invalidates_session(self, auth_service):
        """Test that logout invalidates the session"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        # Verify session is valid
        assert auth_service.validate_session(token) is not None
        
        # Logout
        result = auth_service.logout(token)
        assert result is True
        
        # Verify session is invalid
        assert auth_service.validate_session(token) is None
    
    def test_logout_nonexistent_session(self, auth_service):
        """Test logout with nonexistent session"""
        result = auth_service.logout("nonexistent_token")
        assert result is False
    
    def test_session_timeout(self, auth_service):
        """Test that sessions timeout after inactivity"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        # Manually set last_activity to past
        session = auth_service._sessions[token]
        session['last_activity'] = datetime.now() - timedelta(minutes=31)
        
        # Validate with 30 minute timeout
        result = auth_service.validate_session(token, timeout_minutes=30)
        assert result is None  # Should be expired
    
    def test_session_activity_updates(self, auth_service):
        """Test that session activity timestamp updates"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        session1 = auth_service.validate_session(token)
        time1 = session1['last_activity']
        
        # Small delay
        import time
        time.sleep(0.1)
        
        session2 = auth_service.validate_session(token)
        time2 = session2['last_activity']
        
        assert time2 >= time1  # Activity should be updated


class TestRoleBasedAccessControl:
    """Test role-based access control"""
    
    def test_admin_has_admin_permission(self, auth_service):
        """Test that admin has admin permissions"""
        auth_service.register_user("admin1", "password123", "admin")
        token = auth_service.login("admin1", "password123")
        
        has_permission = auth_service.check_permission(token, "admin")
        assert has_permission is True
    
    def test_admin_has_teacher_permission(self, auth_service):
        """Test that admin has teacher permissions"""
        auth_service.register_user("admin1", "password123", "admin")
        token = auth_service.login("admin1", "password123")
        
        has_permission = auth_service.check_permission(token, "teacher")
        assert has_permission is True
    
    def test_teacher_has_teacher_permission(self, auth_service):
        """Test that teacher has teacher permissions"""
        auth_service.register_user("teacher1", "password123", "teacher")
        token = auth_service.login("teacher1", "password123")
        
        has_permission = auth_service.check_permission(token, "teacher")
        assert has_permission is True
    
    def test_teacher_no_admin_permission(self, auth_service):
        """Test that teacher does not have admin permissions"""
        auth_service.register_user("teacher1", "password123", "teacher")
        token = auth_service.login("teacher1", "password123")
        
        has_permission = auth_service.check_permission(token, "admin")
        assert has_permission is False
    
    def test_get_user_role(self, auth_service):
        """Test getting user role from session"""
        auth_service.register_user("admin1", "password123", "admin")
        token = auth_service.login("admin1", "password123")
        
        role = auth_service.get_user_role(token)
        assert role == "admin"
    
    def test_get_role_invalid_session(self, auth_service):
        """Test getting role with invalid session"""
        role = auth_service.get_user_role("invalid_token")
        assert role is None


class TestRateLimiting:
    """Test rate limiting functionality"""
    
    def test_rate_limit_after_max_attempts(self, auth_service):
        """Test that rate limiting kicks in after max attempts"""
        auth_service.register_user("user1", "password123", "admin")
        
        # Make 5 failed login attempts
        for i in range(5):
            auth_service.login("user1", "wrong_password")
        
        # 6th attempt should be rate limited (even with correct password)
        token = auth_service.login("user1", "password123")
        assert token is None
    
    def test_successful_login_clears_attempts(self, auth_service):
        """Test that successful login clears failed attempts"""
        auth_service.register_user("user1", "password123", "admin")
        
        # Make 3 failed attempts
        for i in range(3):
            auth_service.login("user1", "wrong_password")
        
        # Successful login
        token = auth_service.login("user1", "password123")
        assert token is not None
        
        # Should be able to login again (attempts cleared)
        auth_service.logout(token)
        token2 = auth_service.login("user1", "password123")
        assert token2 is not None


class TestSessionUtilities:
    """Test session utility functions"""
    
    def test_get_active_sessions_count(self, auth_service):
        """Test getting count of active sessions"""
        assert auth_service.get_active_sessions_count() == 0
        
        auth_service.register_user("user1", "password123", "admin")
        auth_service.register_user("user2", "password456", "teacher")
        
        token1 = auth_service.login("user1", "password123")
        assert auth_service.get_active_sessions_count() == 1
        
        token2 = auth_service.login("user2", "password456")
        assert auth_service.get_active_sessions_count() == 2
        
        auth_service.logout(token1)
        assert auth_service.get_active_sessions_count() == 1
    
    def test_cleanup_expired_sessions(self, auth_service):
        """Test cleanup of expired sessions"""
        auth_service.register_user("user1", "password123", "admin")
        token = auth_service.login("user1", "password123")
        
        # Manually expire session
        session = auth_service._sessions[token]
        session['last_activity'] = datetime.now() - timedelta(minutes=31)
        
        assert auth_service.get_active_sessions_count() == 1
        
        # Cleanup with 30 minute timeout
        auth_service.cleanup_expired_sessions(timeout_minutes=30)
        
        assert auth_service.get_active_sessions_count() == 0
