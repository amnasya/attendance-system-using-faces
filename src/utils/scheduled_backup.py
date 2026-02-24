"""Scheduled backup utility for automatic daily backups

This module provides functionality for running automatic backups on a schedule.
Can be used with system schedulers (cron, Task Scheduler, etc.)
"""

import logging
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.utils.backup_db import DatabaseBackupManager


def setup_logging():
    """Setup logging for scheduled backup"""
    log_dir = Path(__file__).parent.parent.parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / 'backup.log'),
            logging.StreamHandler()
        ]
    )


def run_scheduled_backup():
    """Run scheduled backup with rotation"""
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("=" * 60)
        logger.info("Starting scheduled database backup")
        logger.info("=" * 60)
        
        # Create backup manager
        manager = DatabaseBackupManager()
        
        # Create backup
        success, backup_path = manager.create_backup(verify=True)
        
        if success:
            logger.info(f"Backup created successfully: {backup_path}")
            
            # Perform rotation (keep last 7 days)
            removed = manager.rotate_backups(keep_days=7)
            logger.info(f"Backup rotation complete: removed {removed} old backup(s)")
            
            # Log backup info
            info = manager.get_backup_info()
            logger.info(f"Total backups: {info['total_backups']}")
            logger.info(f"Total size: {info['total_size_mb']} MB")
            
            logger.info("Scheduled backup completed successfully")
            return 0
        else:
            logger.error("Backup creation failed")
            return 1
            
    except Exception as e:
        logger.error(f"Error during scheduled backup: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    setup_logging()
    exit_code = run_scheduled_backup()
    sys.exit(exit_code)
