"""User repository for database operations"""
import sqlite3
from typing import Optional, List
from datetime import datetime
from pathlib import Path

from src.models.user import User
from src.utils.config import load_config


class UserRepository:
    """Repository for user data access operations"""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize user repository
        
        Args:
            db_path: Path to database file (uses config if None)
        """
        if db_path is None:
            config = load_config()
            db_path = config['database']['path']
            if not Path(db_path).is_absolute():
                project_root = Path(__file__).parent.parent.parent
                db_path = str(project_root / db_path)
        
        self.db_path = db_path
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection
        
        Returns:
            SQLite connection object
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def create_user(self, user: User) -> bool:
        """Create a new user in the database
        
        Args:
            user: User object to create
            
        Returns:
            True if successful, False otherwise
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO users (username, password_hash, role, created_date)
                VALUES (?, ?, ?, ?)
            """, (user.username, user.password_hash, user.role, user.created_date))
            
            conn.commit()
            conn.close()
            return True
            
        except sqlite3.IntegrityError:
            # Username already exists
            return False
        except sqlite3.Error as e:
            print(f"Database error creating user: {e}")
            return False
    
    def get_user_by_username(self, username: str) -> Optional[User]:
        """Retrieve user by username
        
        Args:
            username: Username to search for
            
        Returns:
            User object if found, None otherwise
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT username, password_hash, role, created_date
                FROM users
                WHERE username = ?
            """, (username,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return User(
                    username=row['username'],
                    password_hash=row['password_hash'],
                    role=row['role'],
                    created_date=datetime.fromisoformat(row['created_date']) 
                        if isinstance(row['created_date'], str) 
                        else row['created_date']
                )
            return None
            
        except sqlite3.Error as e:
            print(f"Database error retrieving user: {e}")
            return None
    
    def get_all_users(self) -> List[User]:
        """Retrieve all users from database
        
        Returns:
            List of User objects
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT username, password_hash, role, created_date
                FROM users
                ORDER BY created_date DESC
            """)
            
            rows = cursor.fetchall()
            conn.close()
            
            users = []
            for row in rows:
                users.append(User(
                    username=row['username'],
                    password_hash=row['password_hash'],
                    role=row['role'],
                    created_date=datetime.fromisoformat(row['created_date']) 
                        if isinstance(row['created_date'], str) 
                        else row['created_date']
                ))
            
            return users
            
        except sqlite3.Error as e:
            print(f"Database error retrieving users: {e}")
            return []
    
    def update_user(self, username: str, password_hash: Optional[str] = None, 
                   role: Optional[str] = None) -> bool:
        """Update user information
        
        Args:
            username: Username of user to update
            password_hash: New password hash (optional)
            role: New role (optional)
            
        Returns:
            True if successful, False otherwise
        """
        if password_hash is None and role is None:
            return False
        
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            updates = []
            params = []
            
            if password_hash is not None:
                updates.append("password_hash = ?")
                params.append(password_hash)
            
            if role is not None:
                if role not in ["admin", "teacher"]:
                    return False
                updates.append("role = ?")
                params.append(role)
            
            params.append(username)
            
            query = f"UPDATE users SET {', '.join(updates)} WHERE username = ?"
            cursor.execute(query, params)
            
            rows_affected = cursor.rowcount
            conn.commit()
            conn.close()
            
            return rows_affected > 0
            
        except sqlite3.Error as e:
            print(f"Database error updating user: {e}")
            return False
    
    def delete_user(self, username: str) -> bool:
        """Delete user from database
        
        Args:
            username: Username of user to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM users WHERE username = ?", (username,))
            
            rows_affected = cursor.rowcount
            conn.commit()
            conn.close()
            
            return rows_affected > 0
            
        except sqlite3.Error as e:
            print(f"Database error deleting user: {e}")
            return False
    
    def user_exists(self, username: str) -> bool:
        """Check if user exists in database
        
        Args:
            username: Username to check
            
        Returns:
            True if user exists, False otherwise
        """
        return self.get_user_by_username(username) is not None
