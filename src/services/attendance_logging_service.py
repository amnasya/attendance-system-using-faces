"""Attendance logging service for automated log management"""
import logging
from datetime import date, datetime, time
from pathlib import Path
from typing import Optional, List
import csv
import shutil

from src.models.attendance import Attendance
from src.repositories.attendance_repository import AttendanceRepository
from src.utils.config import load_config


class AttendanceLoggingService:
    """Service for managing attendance logging with automatic daily log creation"""
    
    def __init__(self, repository: Optional[AttendanceRepository] = None, 
                 config: Optional[dict] = None):
        """Initialize attendance logging service
        
        Args:
            repository: AttendanceRepository instance (creates new if None)
            config: Configuration dictionary (loads from file if None)
        """
        self.repository = repository or AttendanceRepository()
        self.config = config or load_config()
        
        # Setup logging directory
        self.log_dir = Path(self.config.get('logging', {}).get('log_directory', 'logs/'))
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup attendance CSV configuration
        attendance_config = self.config.get('attendance', {})
        self.csv_delimiter = attendance_config.get('csv_format', {}).get('delimiter', ',')
        self.csv_encoding = attendance_config.get('csv_format', {}).get('encoding', 'utf-8')
        self.daily_log_prefix = attendance_config.get('daily_log_prefix', 'attendance_')
        
        # Setup logger
        self.logger = self._setup_logger()
    
    def _setup_logger(self) -> logging.Logger:
        """Setup logger for attendance logging service
        
        Returns:
            Configured logger instance
        """
        logger = logging.getLogger('attendance_logging')
        logger.setLevel(logging.INFO)
        
        # Create file handler for attendance log
        log_file = self.log_dir / self.config.get('logging', {}).get('files', {}).get('attendance', 'attendance.log')
        handler = logging.FileHandler(log_file, encoding='utf-8')
        handler.setLevel(logging.INFO)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        handler.setFormatter(formatter)
        
        logger.addHandler(handler)
        
        return logger

    def record_attendance(self, nis: str, student_name: str, class_name: str,
                         status: str = "Present") -> Optional[int]:
        """Record attendance with automatic daily log creation and error handling
        
        Args:
            nis: Student identification number
            student_name: Student's full name
            class_name: Student's class
            status: Attendance status (default: "Present")
            
        Returns:
            Attendance record ID if successful, None otherwise
            
        Raises:
            ValueError: If duplicate attendance or invalid data
        """
        current_date = date.today()
        current_time = datetime.now().time()
        
        try:
            # Create attendance record
            attendance = Attendance(
                nis=nis,
                student_name=student_name,
                class_name=class_name,
                date=current_date,
                time=current_time,
                status=status
            )
            
            # Save to database with error handling
            attendance_id = self._save_with_retry(attendance)
            
            if attendance_id is not None:
                # Update attendance with the generated ID
                attendance.id = attendance_id
                
                # Log successful attendance
                self.logger.info(
                    f"Attendance recorded: {student_name} (NIS: {nis}, Class: {class_name}) "
                    f"at {current_time.strftime('%H:%M:%S')} on {current_date}"
                )
                
                # Append to daily CSV log (don't fail if CSV write fails)
                try:
                    self._append_to_daily_log(attendance)
                except Exception as csv_error:
                    # Log CSV error but don't fail the entire operation
                    self.logger.error(
                        f"Failed to append to daily CSV log: {str(csv_error)}. "
                        f"Database record was saved successfully.",
                        exc_info=True
                    )
                
                return attendance_id
            else:
                self.logger.error(f"Failed to record attendance for {student_name} (NIS: {nis})")
                return None
                
        except ValueError as e:
            # Handle duplicate attendance or validation errors
            self.logger.warning(f"Attendance recording failed: {str(e)}")
            raise
        except Exception as e:
            # Handle unexpected errors during database save
            self.logger.error(f"Unexpected error recording attendance: {str(e)}", exc_info=True)
            return None
    
    def _save_with_retry(self, attendance: Attendance, max_retries: int = 3) -> Optional[int]:
        """Save attendance record with retry logic to prevent data loss
        
        Args:
            attendance: Attendance record to save
            max_retries: Maximum number of retry attempts
            
        Returns:
            Attendance record ID if successful, None otherwise
        """
        for attempt in range(max_retries):
            try:
                return self.repository.create(attendance)
            except ValueError:
                # Don't retry on validation errors (duplicate, invalid data)
                raise
            except Exception as e:
                if attempt < max_retries - 1:
                    self.logger.warning(
                        f"Database save attempt {attempt + 1} failed: {str(e)}. Retrying..."
                    )
                else:
                    self.logger.error(
                        f"Database save failed after {max_retries} attempts: {str(e)}"
                    )
                    return None
        
        return None
    
    def _append_to_daily_log(self, attendance: Attendance) -> bool:
        """Append attendance record to daily CSV log file
        
        Args:
            attendance: Attendance record to append
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Generate daily log filename
            log_filename = self._get_daily_log_filename(attendance.date)
            log_filepath = self.log_dir / log_filename
            
            # Check if file exists to determine if we need to write header
            file_exists = log_filepath.exists()
            
            # Append to CSV file
            with open(log_filepath, 'a', newline='', encoding=self.csv_encoding) as csvfile:
                fieldnames = ['id', 'nis', 'student_name', 'class_name', 'date', 'time', 'status']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=self.csv_delimiter)
                
                # Write header if new file
                if not file_exists:
                    writer.writeheader()
                
                # Write attendance record
                writer.writerow(attendance.to_dict())
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to append to daily log: {str(e)}", exc_info=True)
            return False
    
    def _get_daily_log_filename(self, target_date: date) -> str:
        """Generate daily log filename for a given date
        
        Args:
            target_date: Date for the log file
            
        Returns:
            Filename string in format: attendance_YYYY-MM-DD.csv
        """
        return f"{self.daily_log_prefix}{target_date.isoformat()}.csv"
    
    def create_daily_log(self, target_date: Optional[date] = None) -> bool:
        """Create daily log file with all attendance records for the date
        
        Args:
            target_date: Date for the log (uses today if None)
            
        Returns:
            True if successful, False otherwise
        """
        if target_date is None:
            target_date = date.today()
        
        try:
            # Get all attendance records for the date
            records = self.repository.get_by_date(target_date)
            
            # Generate log filename
            log_filename = self._get_daily_log_filename(target_date)
            log_filepath = self.log_dir / log_filename
            
            # Export to CSV
            success = self.repository.export_to_csv(records, str(log_filepath))
            
            if success:
                self.logger.info(
                    f"Daily log created: {log_filename} with {len(records)} records"
                )
            else:
                self.logger.error(f"Failed to create daily log: {log_filename}")
            
            return success
            
        except Exception as e:
            self.logger.error(
                f"Error creating daily log for {target_date}: {str(e)}", 
                exc_info=True
            )
            return False
    
    def export_attendance_logs(self, start_date: date, end_date: date, 
                              output_filepath: str) -> bool:
        """Export attendance logs for a date range to CSV file
        
        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            output_filepath: Path to output CSV file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Get all attendance records in date range
            records = self.repository.get_by_date_range(start_date, end_date)
            
            # Export to CSV with error handling
            success = self._export_with_backup(records, output_filepath)
            
            if success:
                self.logger.info(
                    f"Exported {len(records)} attendance records from {start_date} to {end_date}"
                )
            else:
                self.logger.error(f"Failed to export attendance logs to {output_filepath}")
            
            return success
            
        except Exception as e:
            self.logger.error(
                f"Error exporting attendance logs: {str(e)}", 
                exc_info=True
            )
            return False
    
    def _export_with_backup(self, records: List[Attendance], filepath: str) -> bool:
        """Export records with backup to prevent data loss
        
        Args:
            records: List of attendance records to export
            filepath: Path to output file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create temporary file first
            temp_filepath = f"{filepath}.tmp"
            
            # Export to temporary file
            success = self.repository.export_to_csv(records, temp_filepath)
            
            if not success:
                return False
            
            # Backup existing file if it exists
            if Path(filepath).exists():
                backup_filepath = f"{filepath}.backup"
                shutil.copy2(filepath, backup_filepath)
            
            # Move temporary file to final location
            shutil.move(temp_filepath, filepath)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error in export with backup: {str(e)}", exc_info=True)
            
            # Clean up temporary file if it exists
            if Path(f"{filepath}.tmp").exists():
                Path(f"{filepath}.tmp").unlink()
            
            return False
    
    def get_daily_log_path(self, target_date: Optional[date] = None) -> Path:
        """Get the path to the daily log file for a given date
        
        Args:
            target_date: Date for the log (uses today if None)
            
        Returns:
            Path object for the daily log file
        """
        if target_date is None:
            target_date = date.today()
        
        log_filename = self._get_daily_log_filename(target_date)
        return self.log_dir / log_filename
    
    def verify_daily_log(self, target_date: Optional[date] = None) -> bool:
        """Verify that daily log exists and is valid
        
        Args:
            target_date: Date for the log (uses today if None)
            
        Returns:
            True if log exists and is valid, False otherwise
        """
        if target_date is None:
            target_date = date.today()
        
        log_filepath = self.get_daily_log_path(target_date)
        
        if not log_filepath.exists():
            return False
        
        try:
            # Try to read the CSV file to verify it's valid
            with open(log_filepath, 'r', encoding=self.csv_encoding) as csvfile:
                reader = csv.DictReader(csvfile, delimiter=self.csv_delimiter)
                # Check that required fields are present
                required_fields = {'nis', 'student_name', 'class_name', 'date', 'time', 'status'}
                if not required_fields.issubset(set(reader.fieldnames or [])):
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error verifying daily log: {str(e)}")
            return False
