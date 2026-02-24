"""Database backup utility for FASS

This module provides functionality for:
- Automatic daily backups
- Manual backup on demand
- Backup rotation (keep last 7 days)
- Backup integrity verification
"""

import os
import sys
import shutil
import sqlite3
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, List, Tuple
import hashlib
import importlib.util

# Import init_db directly to avoid triggering __init__.py
def _import_init_db():
    """Import init_db module directly without triggering package __init__"""
    init_db_path = Path(__file__).parent / "init_db.py"
    spec = importlib.util.spec_from_file_location("init_db", init_db_path)
    init_db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(init_db)
    return init_db

init_db_module = _import_init_db()
get_db_path = init_db_module.get_db_path
load_config = init_db_module.load_config


logger = logging.getLogger(__name__)


class DatabaseBackupManager:
    """Manager for database backup operations"""
    
    def __init__(self, db_path: Optional[str] = None, backup_dir: Optional[str] = None):
        """Initialize backup manager
        
        Args:
            db_path: Path to database file (uses config if None)
            backup_dir: Path to backup directory (uses config if None)
        """
        self.config = load_config()
        self.db_path = db_path or get_db_path(self.config)
        
        if backup_dir is None:
            backup_dir = self.config['database'].get('backup_path', 'database/backups/')
            if not os.path.isabs(backup_dir):
                project_root = Path(__file__).parent.parent.parent
                backup_dir = project_root / backup_dir
        
        self.backup_dir = Path(backup_dir)
        self._ensure_backup_directory()
    
    def _ensure_backup_directory(self):
        """Ensure backup directory exists"""
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Backup directory ensured at: {self.backup_dir}")
    
    def _generate_backup_filename(self) -> str:
        """Generate backup filename with timestamp
        
        Returns:
            Backup filename in format: fass_backup_YYYYMMDD_HHMMSS_ffffff.db
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return f"fass_backup_{timestamp}.db"
    
    def _calculate_checksum(self, filepath: str) -> str:
        """Calculate SHA256 checksum of a file
        
        Args:
            filepath: Path to file
            
        Returns:
            Hexadecimal checksum string
        """
        sha256_hash = hashlib.sha256()
        
        with open(filepath, "rb") as f:
            # Read file in chunks to handle large files
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        
        return sha256_hash.hexdigest()
    
    def _verify_backup_integrity(self, backup_path: str) -> bool:
        """Verify backup file integrity
        
        Args:
            backup_path: Path to backup file
            
        Returns:
            True if backup is valid, False otherwise
        """
        try:
            # Check if file exists and has content
            if not os.path.exists(backup_path):
                logger.error(f"Backup file does not exist: {backup_path}")
                return False
            
            if os.path.getsize(backup_path) == 0:
                logger.error(f"Backup file is empty: {backup_path}")
                return False
            
            # Try to open and verify database structure
            conn = sqlite3.connect(backup_path)
            cursor = conn.cursor()
            
            try:
                # Check if all required tables exist
                cursor.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name IN ('students', 'attendance', 'users')
                """)
                tables = [row[0] for row in cursor.fetchall()]
                
                expected_tables = {'students', 'attendance', 'users'}
                if set(tables) != expected_tables:
                    logger.error(f"Backup missing tables. Expected: {expected_tables}, Found: {set(tables)}")
                    return False
                
                # Verify database is not corrupted
                cursor.execute("PRAGMA integrity_check")
                result = cursor.fetchone()
                
                if result[0] != 'ok':
                    logger.error(f"Backup integrity check failed: {result[0]}")
                    return False
                
                logger.info(f"Backup integrity verified: {backup_path}")
                return True
                
            finally:
                conn.close()
                
        except sqlite3.Error as e:
            logger.error(f"Error verifying backup integrity: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error verifying backup: {e}")
            return False
    
    def create_backup(self, verify: bool = True) -> Tuple[bool, Optional[str]]:
        """Create a backup of the database
        
        Args:
            verify: Whether to verify backup integrity after creation
            
        Returns:
            Tuple of (success: bool, backup_path: Optional[str])
        """
        try:
            # Check if source database exists
            if not os.path.exists(self.db_path):
                logger.error(f"Source database does not exist: {self.db_path}")
                return False, None
            
            # Generate backup filename
            backup_filename = self._generate_backup_filename()
            backup_path = self.backup_dir / backup_filename
            
            logger.info(f"Creating backup: {backup_path}")
            
            # Use SQLite backup API for safe backup (handles locks)
            source_conn = sqlite3.connect(self.db_path)
            backup_conn = sqlite3.connect(str(backup_path))
            
            try:
                # Perform backup using SQLite's backup API
                with backup_conn:
                    source_conn.backup(backup_conn)
                
                logger.info(f"Backup created successfully: {backup_path}")
                
            finally:
                source_conn.close()
                backup_conn.close()
            
            # Verify backup integrity if requested
            if verify:
                if not self._verify_backup_integrity(str(backup_path)):
                    logger.error("Backup verification failed")
                    # Remove invalid backup
                    os.remove(backup_path)
                    return False, None
            
            # Calculate and log checksum
            checksum = self._calculate_checksum(str(backup_path))
            logger.info(f"Backup checksum (SHA256): {checksum}")
            
            # Save checksum to file
            checksum_path = backup_path.with_suffix('.db.sha256')
            with open(checksum_path, 'w') as f:
                f.write(f"{checksum}  {backup_filename}\n")
            
            return True, str(backup_path)
            
        except sqlite3.Error as e:
            logger.error(f"Database error during backup: {e}")
            return False, None
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False, None
    
    def get_backup_files(self) -> List[Tuple[Path, datetime]]:
        """Get list of backup files with their timestamps
        
        Returns:
            List of tuples (backup_path, creation_time)
        """
        backups = []
        
        try:
            for file in self.backup_dir.glob("fass_backup_*.db"):
                # Get file creation time
                creation_time = datetime.fromtimestamp(file.stat().st_mtime)
                backups.append((file, creation_time))
            
            # Sort by creation time (newest first)
            backups.sort(key=lambda x: x[1], reverse=True)
            
        except Exception as e:
            logger.error(f"Error listing backup files: {e}")
        
        return backups
    
    def rotate_backups(self, keep_days: int = 7) -> int:
        """Remove old backups, keeping only the last N days
        
        Args:
            keep_days: Number of days of backups to keep (default: 7)
            
        Returns:
            Number of backups removed
        """
        try:
            backups = self.get_backup_files()
            cutoff_date = datetime.now() - timedelta(days=keep_days)
            
            removed_count = 0
            
            for backup_path, creation_time in backups:
                if creation_time < cutoff_date:
                    try:
                        # Remove backup file
                        backup_path.unlink()
                        logger.info(f"Removed old backup: {backup_path}")
                        
                        # Remove checksum file if exists
                        checksum_path = backup_path.with_suffix('.db.sha256')
                        if checksum_path.exists():
                            checksum_path.unlink()
                        
                        removed_count += 1
                        
                    except Exception as e:
                        logger.error(f"Error removing backup {backup_path}: {e}")
            
            if removed_count > 0:
                logger.info(f"Backup rotation complete: removed {removed_count} old backup(s)")
            else:
                logger.debug("No old backups to remove")
            
            return removed_count
            
        except Exception as e:
            logger.error(f"Error during backup rotation: {e}")
            return 0
    
    def restore_backup(self, backup_path: str, verify: bool = True) -> bool:
        """Restore database from a backup
        
        Args:
            backup_path: Path to backup file
            verify: Whether to verify backup before restoring
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Verify backup integrity before restoring
            if verify:
                if not self._verify_backup_integrity(backup_path):
                    logger.error("Cannot restore: backup verification failed")
                    return False
            
            # Create a backup of current database before restoring
            logger.info("Creating safety backup of current database...")
            safety_backup_path = self.backup_dir / f"pre_restore_{self._generate_backup_filename()}"
            
            if os.path.exists(self.db_path):
                shutil.copy2(self.db_path, safety_backup_path)
                logger.info(f"Safety backup created: {safety_backup_path}")
            
            # Restore backup
            logger.info(f"Restoring database from: {backup_path}")
            shutil.copy2(backup_path, self.db_path)
            
            # Verify restored database
            if verify:
                if not self._verify_backup_integrity(self.db_path):
                    logger.error("Restored database verification failed")
                    # Restore safety backup
                    if safety_backup_path.exists():
                        logger.info("Restoring safety backup...")
                        shutil.copy2(safety_backup_path, self.db_path)
                    return False
            
            logger.info("Database restored successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
            return False
    
    def get_backup_info(self) -> dict:
        """Get information about backups
        
        Returns:
            Dictionary with backup statistics
        """
        backups = self.get_backup_files()
        
        total_size = sum(backup[0].stat().st_size for backup in backups)
        
        info = {
            'backup_directory': str(self.backup_dir),
            'total_backups': len(backups),
            'total_size_bytes': total_size,
            'total_size_mb': round(total_size / (1024 * 1024), 2),
            'oldest_backup': backups[-1][1].isoformat() if backups else None,
            'newest_backup': backups[0][1].isoformat() if backups else None,
            'backups': [
                {
                    'filename': backup[0].name,
                    'path': str(backup[0]),
                    'created': backup[1].isoformat(),
                    'size_bytes': backup[0].stat().st_size,
                    'size_mb': round(backup[0].stat().st_size / (1024 * 1024), 2)
                }
                for backup in backups
            ]
        }
        
        return info


def create_backup(verify: bool = True) -> bool:
    """Create a database backup (convenience function)
    
    Args:
        verify: Whether to verify backup integrity
        
    Returns:
        True if successful, False otherwise
    """
    manager = DatabaseBackupManager()
    success, backup_path = manager.create_backup(verify=verify)
    
    if success:
        print(f"[OK] Backup created successfully: {backup_path}")
        
        # Perform rotation
        removed = manager.rotate_backups()
        if removed > 0:
            print(f"[OK] Removed {removed} old backup(s)")
    else:
        print("[X] Backup creation failed")
    
    return success


def list_backups():
    """List all available backups"""
    manager = DatabaseBackupManager()
    info = manager.get_backup_info()
    
    print("\n" + "=" * 60)
    print("Database Backups")
    print("=" * 60)
    print(f"Backup Directory: {info['backup_directory']}")
    print(f"Total Backups: {info['total_backups']}")
    print(f"Total Size: {info['total_size_mb']} MB")
    
    if info['total_backups'] > 0:
        print(f"Oldest: {info['oldest_backup']}")
        print(f"Newest: {info['newest_backup']}")
        print("\nBackup Files:")
        print("-" * 60)
        
        for backup in info['backups']:
            print(f"  {backup['filename']}")
            print(f"    Created: {backup['created']}")
            print(f"    Size: {backup['size_mb']} MB")
            print()
    else:
        print("\nNo backups found")
    
    print("=" * 60)


def restore_backup(backup_path: str) -> bool:
    """Restore database from backup (convenience function)
    
    Args:
        backup_path: Path to backup file
        
    Returns:
        True if successful, False otherwise
    """
    manager = DatabaseBackupManager()
    
    print(f"\nRestoring database from: {backup_path}")
    print("WARNING: This will replace the current database!")
    
    response = input("Continue? (yes/no): ")
    if response.lower() != 'yes':
        print("Restore cancelled")
        return False
    
    success = manager.restore_backup(backup_path)
    
    if success:
        print("[OK] Database restored successfully")
    else:
        print("[X] Database restore failed")
    
    return success


if __name__ == "__main__":
    import sys
    import argparse
    
    # Configure logging for standalone execution
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('logs/system.log'),
            logging.StreamHandler()
        ]
    )
    
    parser = argparse.ArgumentParser(
        description='Database Backup Utility for FASS',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.utils.backup_db --backup          # Create backup
  python -m src.utils.backup_db --list            # List backups
  python -m src.utils.backup_db --rotate          # Remove old backups
  python -m src.utils.backup_db --restore <file>  # Restore from backup
        """
    )
    
    parser.add_argument('--backup', action='store_true',
                       help='Create a new backup')
    parser.add_argument('--list', action='store_true',
                       help='List all backups')
    parser.add_argument('--rotate', action='store_true',
                       help='Remove old backups (keep last 7 days)')
    parser.add_argument('--restore', type=str, metavar='FILE',
                       help='Restore database from backup file')
    parser.add_argument('--no-verify', action='store_true',
                       help='Skip backup verification')
    parser.add_argument('--keep-days', type=int, default=7,
                       help='Number of days to keep backups (default: 7)')
    
    args = parser.parse_args()
    
    verify = not args.no_verify
    
    if args.backup:
        create_backup(verify=verify)
    elif args.list:
        list_backups()
    elif args.rotate:
        manager = DatabaseBackupManager()
        removed = manager.rotate_backups(keep_days=args.keep_days)
        print(f"[OK] Removed {removed} old backup(s)")
    elif args.restore:
        restore_backup(args.restore)
    else:
        parser.print_help()
