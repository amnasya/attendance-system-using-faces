"""Authentication and authorization service"""
import bcrypt
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import secrets

from src.models.user import User
from src.repositories.user_repository import UserRepository

# Configure security audit logger
security_logger = logging.getLogger('security_audit')
security_logger.setLevel(logging.INFO)


class AuthService:
    """Service for authentication and authorization operations"""
    
    def __init__(self, user_repository: Optional[UserRepository] = None):
        """Initialize authentication service
        
        Args:
            user_repository: UserRepository instance (creates new if None)
        """
        self.user_repository = user_repository or UserRepository()
        self._sessions: Dict[str, Dict[str, Any]] = {}  # session_token -> session_data
        self._login_attempts: Dict[str, list] = {}  # username -> list of attempt timestamps
    
    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt
        
        Args:
            password: Plain text password
            
        Returns:
            Hashed password as string
        """
        # Use bcrypt with cost factor 12 as specified in design
        # Truncate password to 72 bytes as per bcrypt limitation
        password_bytes = password.encode('utf-8')[:72]
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(password_bytes, salt)
        return hashed.decode('utf-8')
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify a password against its hash
        
        Args:
            password: Plain text password to verify
            password_hash: Hashed password to compare against
            
        Returns:
            True if password matches, False otherwise
        """
        try:
            # Truncate password to 72 bytes as per bcrypt limitation
            password_bytes = password.encode('utf-8')[:72]
            return bcrypt.checkpw(password_bytes, password_hash.encode('utf-8'))
        except Exception:
            return False
    
    def register_user(self, username: str, password: str, role: str) -> bool:
        """Register a new user
        
        Args:
            username: Username for new user
            password: Plain text password (will be hashed)
            role: User role ("admin" or "teacher")
            
        Returns:
            True if registration successful, False otherwise
        """
        if not username or not password:
            security_logger.warning(f"User registration failed: empty username or password")
            return False
        
        if role not in ["admin", "teacher"]:
            security_logger.warning(f"User registration failed: invalid role '{role}' for user '{username}'")
            return False
        
        # Check if user already exists
        if self.user_repository.user_exists(username):
            security_logger.warning(f"User registration failed: username '{username}' already exists")
            return False
        
        # Hash password and create user
        password_hash = self.hash_password(password)
        user = User(
            username=username,
            password_hash=password_hash,
            role=role,
            created_date=datetime.now()
        )
        
        result = self.user_repository.create_user(user)
        if result:
            security_logger.info(f"New user registered: {username}, role: {role}")
        return result
    
    def _check_rate_limit(self, username: str, max_attempts: int = 5, 
                         window_minutes: int = 15) -> bool:
        """Check if user has exceeded login attempt rate limit
        
        Args:
            username: Username to check
            max_attempts: Maximum attempts allowed in window
            window_minutes: Time window in minutes
            
        Returns:
            True if rate limit exceeded, False otherwise
        """
        now = datetime.now()
        cutoff = now - timedelta(minutes=window_minutes)
        
        # Clean up old attempts
        if username in self._login_attempts:
            self._login_attempts[username] = [
                attempt for attempt in self._login_attempts[username]
                if attempt > cutoff
            ]
        else:
            self._login_attempts[username] = []
        
        # Check if rate limit exceeded
        return len(self._login_attempts[username]) >= max_attempts
    
    def _record_login_attempt(self, username: str):
        """Record a login attempt for rate limiting
        
        Args:
            username: Username that attempted login
        """
        if username not in self._login_attempts:
            self._login_attempts[username] = []
        self._login_attempts[username].append(datetime.now())
    
    def login(self, username: str, password: str) -> Optional[str]:
        """Authenticate user and create session
        
        Args:
            username: Username
            password: Plain text password
            
        Returns:
            Session token if successful, None otherwise
        """
        # Check rate limit
        if self._check_rate_limit(username):
            security_logger.warning(f"Rate limit exceeded for user: {username}")
            return None
        
        # Record attempt
        self._record_login_attempt(username)
        
        # Retrieve user
        user = self.user_repository.get_user_by_username(username)
        if not user:
            security_logger.warning(f"Login attempt for non-existent user: {username}")
            return None
        
        # Verify password
        if not self.verify_password(password, user.password_hash):
            security_logger.warning(f"Failed login attempt for user: {username}")
            return None
        
        # Create session
        session_token = secrets.token_urlsafe(32)
        self._sessions[session_token] = {
            'username': username,
            'role': user.role,
            'created_at': datetime.now(),
            'last_activity': datetime.now()
        }
        
        # Clear login attempts on successful login
        if username in self._login_attempts:
            self._login_attempts[username] = []
        
        security_logger.info(f"Successful login for user: {username}, role: {user.role}")
        return session_token
    
    def logout(self, session_token: str) -> bool:
        """Logout user and destroy session
        
        Args:
            session_token: Session token to invalidate
            
        Returns:
            True if successful, False if session not found
        """
        if session_token in self._sessions:
            username = self._sessions[session_token]['username']
            del self._sessions[session_token]
            security_logger.info(f"User logged out: {username}")
            return True
        return False
    
    def validate_session(self, session_token: str, 
                        timeout_minutes: int = 30) -> Optional[Dict[str, Any]]:
        """Validate session token and check timeout
        
        Args:
            session_token: Session token to validate
            timeout_minutes: Session timeout in minutes
            
        Returns:
            Session data if valid, None otherwise
        """
        if session_token not in self._sessions:
            return None
        
        session = self._sessions[session_token]
        now = datetime.now()
        
        # Check timeout
        if now - session['last_activity'] > timedelta(minutes=timeout_minutes):
            del self._sessions[session_token]
            return None
        
        # Update last activity
        session['last_activity'] = now
        
        return session
    
    def get_user_role(self, session_token: str) -> Optional[str]:
        """Get role of authenticated user
        
        Args:
            session_token: Session token
            
        Returns:
            User role if session valid, None otherwise
        """
        session = self.validate_session(session_token)
        if session:
            return session['role']
        return None
    
    def check_permission(self, session_token: str, required_role: str) -> bool:
        """Check if user has required role permission
        
        Args:
            session_token: Session token
            required_role: Required role ("admin" or "teacher")
            
        Returns:
            True if user has permission, False otherwise
        """
        role = self.get_user_role(session_token)
        if not role:
            return False
        
        # Admin has access to everything
        if role == "admin":
            return True
        
        # Teacher only has access to teacher features
        if required_role == "teacher" and role == "teacher":
            return True
        
        return False
    
    def get_active_sessions_count(self) -> int:
        """Get count of active sessions
        
        Returns:
            Number of active sessions
        """
        return len(self._sessions)
    
    def cleanup_expired_sessions(self, timeout_minutes: int = 30):
        """Remove expired sessions
        
        Args:
            timeout_minutes: Session timeout in minutes
        """
        now = datetime.now()
        expired = []
        
        for token, session in self._sessions.items():
            if now - session['last_activity'] > timedelta(minutes=timeout_minutes):
                expired.append(token)
        
        for token in expired:
            del self._sessions[token]
