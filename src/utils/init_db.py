"""Database initialization script for FASS"""
import sqlite3
import os
from pathlib import Path
from typing import Optional
import yaml


def load_config() -> dict:
    """Load configuration from config.yaml
    
    Returns:
        Configuration dictionary
    """
    config_path = Path(__file__).parent.parent.parent / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def get_db_path(config: Optional[dict] = None) -> str:
    """Get database path from configuration
    
    Args:
        config: Configuration dictionary (loads from file if None)
        
    Returns:
        Absolute path to database file
    """
    if config is None:
        config = load_config()
    
    db_path = config['database']['path']
    # Convert to absolute path relative to project root
    if not os.path.isabs(db_path):
        project_root = Path(__file__).parent.parent.parent
        db_path = project_root / db_path
    
    return str(db_path)


def create_database(db_path: Optional[str] = None, config: Optional[dict] = None) -> None:
    """Create database with schema and indexes
    
    Args:
        db_path: Path to database file (uses config if None)
        config: Configuration dictionary (loads from file if None)
    """
    if config is None:
        config = load_config()
    
    if db_path is None:
        db_path = get_db_path(config)
    
    # Ensure database directory exists
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    
    # Create backup directory if enabled
    if config['database'].get('backup_enabled', False):
        backup_path = config['database'].get('backup_path', 'database/backups/')
        if not os.path.isabs(backup_path):
            project_root = Path(__file__).parent.parent.parent
            backup_path = project_root / backup_path
        os.makedirs(backup_path, exist_ok=True)
    
    # Connect to database (creates file if doesn't exist)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Create students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                nis TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                num_encodings INTEGER DEFAULT 0
            )
        """)
        
        # Create attendance table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nis TEXT NOT NULL,
                student_name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                date DATE NOT NULL,
                time TIME NOT NULL,
                status TEXT DEFAULT 'Present',
                FOREIGN KEY (nis) REFERENCES students(nis),
                UNIQUE(nis, date)
            )
        """)
        
        # Create users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes for performance optimization
        
        # Index on students.nis (already primary key, so indexed by default)
        
        # Composite index on attendance (nis, date) for duplicate detection
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_attendance_nis_date 
            ON attendance(nis, date)
        """)
        
        # Index on attendance.date for date-range queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_attendance_date 
            ON attendance(date)
        """)
        
        # Index on attendance.class_name for class filtering
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_attendance_class 
            ON attendance(class_name)
        """)
        
        # Index on students.class_name for class filtering
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_students_class 
            ON students(class_name)
        """)
        
        # Commit changes
        conn.commit()
        
        print(f"Database initialized successfully at: {db_path}")
        print("Tables created: students, attendance, users")
        print("Indexes created for optimized queries")
        
    except sqlite3.Error as e:
        print(f"Error creating database: {e}")
        conn.rollback()
        raise
    
    finally:
        conn.close()


def verify_database(db_path: Optional[str] = None) -> bool:
    """Verify database schema is correct
    
    Args:
        db_path: Path to database file (uses config if None)
        
    Returns:
        True if database schema is valid, False otherwise
    """
    if db_path is None:
        db_path = get_db_path()
    
    if not os.path.exists(db_path):
        print(f"Database does not exist at: {db_path}")
        return False
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if all tables exist
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name IN ('students', 'attendance', 'users')
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        expected_tables = {'students', 'attendance', 'users'}
        if set(tables) != expected_tables:
            print(f"Missing tables. Expected: {expected_tables}, Found: {set(tables)}")
            return False
        
        # Check if indexes exist
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='index' AND name LIKE 'idx_%'
        """)
        indexes = [row[0] for row in cursor.fetchall()]
        
        expected_indexes = {
            'idx_attendance_nis_date',
            'idx_attendance_date',
            'idx_attendance_class',
            'idx_students_class'
        }
        
        if not expected_indexes.issubset(set(indexes)):
            print(f"Missing indexes. Expected: {expected_indexes}, Found: {set(indexes)}")
            return False
        
        print("Database schema verification passed")
        return True
        
    except sqlite3.Error as e:
        print(f"Error verifying database: {e}")
        return False
    
    finally:
        conn.close()


def reset_database(db_path: Optional[str] = None) -> None:
    """Reset database by dropping all tables and recreating schema
    
    WARNING: This will delete all data!
    
    Args:
        db_path: Path to database file (uses config if None)
    """
    if db_path is None:
        db_path = get_db_path()
    
    if not os.path.exists(db_path):
        print(f"Database does not exist at: {db_path}")
        create_database(db_path)
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Drop all tables
        cursor.execute("DROP TABLE IF EXISTS attendance")
        cursor.execute("DROP TABLE IF EXISTS students")
        cursor.execute("DROP TABLE IF EXISTS users")
        
        conn.commit()
        print("All tables dropped")
        
    except sqlite3.Error as e:
        print(f"Error resetting database: {e}")
        conn.rollback()
        raise
    
    finally:
        conn.close()
    
    # Recreate database
    create_database(db_path)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--reset":
        response = input("WARNING: This will delete all data. Continue? (yes/no): ")
        if response.lower() == 'yes':
            reset_database()
        else:
            print("Reset cancelled")
    elif len(sys.argv) > 1 and sys.argv[1] == "--verify":
        verify_database()
    else:
        create_database()
