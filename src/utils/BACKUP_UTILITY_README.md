# Database Backup Utility

## Overview

The database backup utility provides comprehensive backup and restore functionality for the FASS database. It includes automatic daily backups, manual backup creation, backup rotation, and integrity verification.

## Features

- **Manual Backup Creation**: Create database backups on demand
- **Automatic Daily Backups**: Schedule backups to run automatically
- **Backup Rotation**: Automatically remove old backups (keeps last 7 days by default)
- **Integrity Verification**: Verify backup integrity after creation
- **Checksum Generation**: Generate SHA256 checksums for backup files
- **Safe Restore**: Create safety backup before restoring
- **Locked Database Support**: Works even when database is in use

## Usage

### Command Line Interface

#### Create a Backup

```bash
# Using main application
python main.py --backup

# Using backup utility directly
python src/utils/backup_db.py --backup

# Create backup without verification (faster)
python src/utils/backup_db.py --backup --no-verify
```

#### List Available Backups

```bash
# Using main application
python main.py --list-backups

# Using backup utility directly
python src/utils/backup_db.py --list
```

#### Rotate Backups (Remove Old Backups)

```bash
# Remove backups older than 7 days (default)
python src/utils/backup_db.py --rotate

# Remove backups older than 30 days
python src/utils/backup_db.py --rotate --keep-days 30
```

#### Restore from Backup

```bash
python src/utils/backup_db.py --restore <backup_file_path>
```

**Warning**: Restoring will replace the current database. A safety backup is created automatically before restoration.

### Interactive Menu

Launch the main application and select option 6 or 7:

```bash
python main.py
```

- Option 6: Backup Database - Create a new backup
- Option 7: List Backups - View all available backups

### Programmatic Usage

```python
from src.utils.backup_db import DatabaseBackupManager

# Create backup manager
manager = DatabaseBackupManager()

# Create a backup
success, backup_path = manager.create_backup(verify=True)
if success:
    print(f"Backup created: {backup_path}")

# List all backups
backups = manager.get_backup_files()
for backup_path, creation_time in backups:
    print(f"{backup_path.name} - {creation_time}")

# Get backup information
info = manager.get_backup_info()
print(f"Total backups: {info['total_backups']}")
print(f"Total size: {info['total_size_mb']} MB")

# Rotate backups (keep last 7 days)
removed = manager.rotate_backups(keep_days=7)
print(f"Removed {removed} old backup(s)")

# Restore from backup
success = manager.restore_backup(backup_path, verify=True)
if success:
    print("Database restored successfully")
```

## Automatic Daily Backups

### Using Task Scheduler (Windows)

1. Open Task Scheduler
2. Create a new task
3. Set trigger to run daily at desired time
4. Set action to run:
   ```
   python C:\path\to\project\src\utils\scheduled_backup.py
   ```

### Using Cron (Linux/macOS)

Add to crontab:

```bash
# Run daily at 2 AM
0 2 * * * cd /path/to/project && python src/utils/scheduled_backup.py
```

## Backup File Format

Backup files are named with the following format:

```
fass_backup_YYYYMMDD_HHMMSS_ffffff.db
```

Example: `fass_backup_20251123_020006_521482.db`

Each backup also has an associated checksum file:

```
fass_backup_YYYYMMDD_HHMMSS_ffffff.db.sha256
```

## Configuration

Backup settings are configured in `config.yaml`:

```yaml
database:
  path: "database/fass.db"
  backup_enabled: true
  backup_interval_hours: 24
  backup_path: "database/backups/"
```

## Backup Rotation

By default, backups older than 7 days are automatically removed when creating a new backup or running rotation manually. This prevents disk space from filling up with old backups.

To change the retention period:

```bash
python src/utils/backup_db.py --rotate --keep-days 30
```

## Integrity Verification

All backups are verified after creation to ensure they are valid and not corrupted. Verification includes:

1. File exists and has content
2. Database structure is intact (all tables present)
3. SQLite integrity check passes
4. SHA256 checksum is generated

## Safety Features

- **Locked Database Support**: Uses SQLite's backup API which works even when the database is in use
- **Safety Backup**: Creates a backup of the current database before restoring
- **Verification**: Verifies backup integrity before and after restoration
- **Atomic Operations**: Uses database transactions for safe operations
- **Error Handling**: Comprehensive error handling with detailed logging

## Troubleshooting

### Backup Creation Fails

- Check that the database file exists
- Ensure you have write permissions to the backup directory
- Check available disk space
- Review logs in `logs/system.log`

### Backup Verification Fails

- The backup file may be corrupted
- Check disk space during backup creation
- Try creating a new backup

### Restore Fails

- Verify the backup file is valid
- Ensure no other processes are using the database
- Check file permissions
- Review logs for detailed error messages

## Logging

All backup operations are logged to:

- `logs/system.log` - General backup operations
- `logs/backup.log` - Scheduled backup operations (when using scheduled_backup.py)

Log entries include:

- Backup creation timestamps
- Backup file paths
- Verification results
- Checksum values
- Rotation operations
- Error messages

## Best Practices

1. **Regular Backups**: Schedule daily backups during off-peak hours
2. **Verify Backups**: Always verify backups after creation
3. **Test Restores**: Periodically test restoring from backups
4. **Monitor Disk Space**: Ensure adequate disk space for backups
5. **Keep Multiple Backups**: Don't rely on a single backup
6. **Secure Backups**: Store backups in a secure location
7. **Document Procedures**: Document your backup and restore procedures

## Requirements

- Python 3.8+
- SQLite3 (included with Python)
- Write permissions to backup directory
- Sufficient disk space for backups

## Related Files

- `src/utils/backup_db.py` - Main backup utility
- `src/utils/scheduled_backup.py` - Scheduled backup script
- `tests/test_backup_utility.py` - Unit tests
- `config.yaml` - Configuration file
