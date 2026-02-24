"""Unit tests for database backup utility"""

import os
import sqlite3
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timedelta
import pytest

from src.utils.backup_db import DatabaseBackupManager
from src.utils.init_db import create_database


class TestDatabaseBackupManager:
    """Test database backup manager functionality"""
    
    @pytest.fixture
    def temp_dirs(self):
        """Create temporary directories for testing"""
        temp_dir = tempfile.mkdtemp()
        db_dir = Path(temp_dir) / "database"
        backup_dir = Path(temp_dir) / "backups"
        
        db_dir.mkdir(parents=True)
        backup_dir.mkdir(parents=True)
        
        db_path = db_dir / "test.db"
        
        yield str(db_path), str(backup_dir)
        
        # Cleanup
        shutil.rmtree(temp_dir)
    
    @pytest.fixture
    def test_database(self, temp_dirs):
        """Create a test database with sample data"""
        db_path, backup_dir = temp_dirs
        
        # Create database with schema
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute("""
            CREATE TABLE students (
                nis TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                class_name TEXT NOT NULL,
                registered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                num_encodings INTEGER DEFAULT 0
            )
        """)
        
        cursor.execute("""
            CREATE TABLE attendance (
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
        
        cursor.execute("""
            CREATE TABLE users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                created_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Insert sample data
        cursor.execute("""
            INSERT INTO students (nis, name, class_name, num_encodings)
            VALUES ('12345', 'Test Student', '10A', 10)
        """)
        
        cursor.execute("""
            INSERT INTO attendance (nis, student_name, class_name, date, time, status)
            VALUES ('12345', 'Test Student', '10A', '2025-11-23', '08:00:00', 'Present')
        """)
        
        conn.commit()
        conn.close()
        
        return db_path, backup_dir
    
    def test_create_backup(self, test_database):
        """Test creating a backup"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        success, backup_path = manager.create_backup(verify=True)
        
        assert success is True
        assert backup_path is not None
        assert os.path.exists(backup_path)
        
        # Check backup file has content
        assert os.path.getsize(backup_path) > 0
        
        # Check checksum file was created
        checksum_path = Path(backup_path).with_suffix('.db.sha256')
        assert checksum_path.exists()
    
    def test_backup_integrity_verification(self, test_database):
        """Test backup integrity verification"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        success, backup_path = manager.create_backup(verify=True)
        
        assert success is True
        
        # Verify the backup
        is_valid = manager._verify_backup_integrity(backup_path)
        assert is_valid is True
    
    def test_backup_contains_data(self, test_database):
        """Test that backup contains the original data"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        success, backup_path = manager.create_backup(verify=True)
        
        assert success is True
        
        # Open backup and verify data
        conn = sqlite3.connect(backup_path)
        cursor = conn.cursor()
        
        # Check student data
        cursor.execute("SELECT * FROM students WHERE nis = '12345'")
        student = cursor.fetchone()
        assert student is not None
        assert student[1] == 'Test Student'
        
        # Check attendance data
        cursor.execute("SELECT * FROM attendance WHERE nis = '12345'")
        attendance = cursor.fetchone()
        assert attendance is not None
        
        conn.close()
    
    def test_backup_rotation(self, test_database):
        """Test backup rotation removes old backups"""
        import time
        
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        
        # Create multiple backups with slight delays to ensure unique timestamps
        for i in range(5):
            success, backup_path = manager.create_backup(verify=False)
            assert success is True
            time.sleep(0.1)  # Small delay to ensure unique timestamps
        
        # Get all backups
        backups_before = manager.get_backup_files()
        assert len(backups_before) == 5
        
        # Manually set old modification times for some backups
        for i, (backup_path, _) in enumerate(backups_before[:3]):
            # Set modification time to 10 days ago
            old_time = (datetime.now() - timedelta(days=10)).timestamp()
            os.utime(backup_path, (old_time, old_time))
        
        # Rotate backups (keep last 7 days)
        removed = manager.rotate_backups(keep_days=7)
        
        # Should have removed 3 old backups
        assert removed == 3
        
        # Check remaining backups
        backups_after = manager.get_backup_files()
        assert len(backups_after) == 2
    
    def test_get_backup_info(self, test_database):
        """Test getting backup information"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        
        # Create a backup
        manager.create_backup(verify=False)
        
        # Get backup info
        info = manager.get_backup_info()
        
        assert info['total_backups'] == 1
        assert info['total_size_bytes'] > 0
        assert info['total_size_mb'] > 0
        assert info['oldest_backup'] is not None
        assert info['newest_backup'] is not None
        assert len(info['backups']) == 1
    
    def test_restore_backup(self, test_database):
        """Test restoring from backup"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        
        # Create backup
        success, backup_path = manager.create_backup(verify=True)
        assert success is True
        
        # Modify original database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM students WHERE nis = '12345'")
        conn.commit()
        conn.close()
        
        # Verify student is deleted
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE nis = '12345'")
        assert cursor.fetchone() is None
        conn.close()
        
        # Restore backup
        success = manager.restore_backup(backup_path, verify=True)
        assert success is True
        
        # Verify student is restored
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE nis = '12345'")
        student = cursor.fetchone()
        assert student is not None
        assert student[1] == 'Test Student'
        conn.close()
    
    def test_backup_with_locked_database(self, test_database):
        """Test backup works even with locked database"""
        db_path, backup_dir = test_database
        
        # Keep a connection open (simulating active use)
        conn = sqlite3.connect(db_path)
        
        try:
            manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
            success, backup_path = manager.create_backup(verify=True)
            
            # SQLite backup API should handle this gracefully
            assert success is True
            assert backup_path is not None
        finally:
            conn.close()
    
    def test_backup_nonexistent_database(self, temp_dirs):
        """Test backup fails gracefully for nonexistent database"""
        db_path, backup_dir = temp_dirs
        
        # Don't create database
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        success, backup_path = manager.create_backup(verify=True)
        
        assert success is False
        assert backup_path is None
    
    def test_verify_corrupted_backup(self, test_database):
        """Test verification detects corrupted backup"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        
        # Create a corrupted backup file
        corrupted_path = Path(backup_dir) / "corrupted.db"
        with open(corrupted_path, 'w') as f:
            f.write("This is not a valid SQLite database")
        
        # Verification should fail
        is_valid = manager._verify_backup_integrity(str(corrupted_path))
        assert is_valid is False
    
    def test_backup_filename_format(self, test_database):
        """Test backup filename has correct format"""
        db_path, backup_dir = test_database
        
        manager = DatabaseBackupManager(db_path=db_path, backup_dir=backup_dir)
        success, backup_path = manager.create_backup(verify=False)
        
        assert success is True
        
        # Check filename format: fass_backup_YYYYMMDD_HHMMSS_ffffff.db
        filename = Path(backup_path).name
        assert filename.startswith('fass_backup_')
        assert filename.endswith('.db')
        
        # Extract timestamp part
        timestamp_part = filename.replace('fass_backup_', '').replace('.db', '')
        
        # Should be able to parse as datetime
        try:
            datetime.strptime(timestamp_part, '%Y%m%d_%H%M%S_%f')
        except ValueError:
            pytest.fail("Backup filename timestamp format is invalid")
