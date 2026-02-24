"""Attendance repository for database operations"""
import sqlite3
import csv
from typing import Optional, List
from datetime import date, time, datetime
from pathlib import Path

from src.models.attendance import Attendance
from src.utils.init_db import get_db_path


class AttendanceRepository:
    """Repository for attendance data access operations"""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize repository with database connection
        
        Args:
            db_path: Path to database file (uses config if None)
        """
        self.db_path = db_path or get_db_path()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection
        
        Returns:
            SQLite connection object
        """
        conn = sqlite3.connect(self.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        return conn
    
    def create(self, attendance: Attendance) -> Optional[int]:
        """Create a new attendance record
        
        Args:
            attendance: Attendance object to create
            
        Returns:
            ID of created record if successful, None otherwise
            
        Raises:
            ValueError: If duplicate attendance for same student and date
            sqlite3.Error: If database operation fails
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO attendance (nis, student_name, class_name, date, time, status)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                attendance.nis,
                attendance.student_name,
                attendance.class_name,
                attendance.date.isoformat(),
                attendance.time.isoformat(),
                attendance.status
            ))
            
            conn.commit()
            return cursor.lastrowid
            
        except sqlite3.IntegrityError as e:
            if "UNIQUE constraint failed" in str(e):
                raise ValueError(
                    f"Attendance already recorded for student {attendance.nis} on {attendance.date}"
                )
            raise
        
        finally:
            conn.close()
    
    def get_by_id(self, attendance_id: int) -> Optional[Attendance]:
        """Retrieve attendance record by ID
        
        Args:
            attendance_id: Attendance record ID
            
        Returns:
            Attendance object if found, None otherwise
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT id, nis, student_name, class_name, date, time, status
                FROM attendance
                WHERE id = ?
            """, (attendance_id,))
            
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return self._row_to_attendance(row)
            
        finally:
            conn.close()
    
    def get_by_date(self, target_date: date) -> List[Attendance]:
        """Retrieve all attendance records for a specific date
        
        Args:
            target_date: Date to query
            
        Returns:
            List of Attendance objects for the date
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT id, nis, student_name, class_name, date, time, status
                FROM attendance
                WHERE date = ?
                ORDER BY time
            """, (target_date.isoformat(),))
            
            rows = cursor.fetchall()
            return [self._row_to_attendance(row) for row in rows]
            
        finally:
            conn.close()
    
    def get_by_student(self, nis: str, start_date: Optional[date] = None, 
                      end_date: Optional[date] = None) -> List[Attendance]:
        """Retrieve attendance records for a student in date range
        
        Args:
            nis: Student identification number
            start_date: Start of date range (inclusive), None for no lower bound
            end_date: End of date range (inclusive), None for no upper bound
            
        Returns:
            List of Attendance objects for the student
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            query = """
                SELECT id, nis, student_name, class_name, date, time, status
                FROM attendance
                WHERE nis = ?
            """
            params = [nis]
            
            if start_date is not None:
                query += " AND date >= ?"
                params.append(start_date.isoformat())
            
            if end_date is not None:
                query += " AND date <= ?"
                params.append(end_date.isoformat())
            
            query += " ORDER BY date DESC, time DESC"
            
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            return [self._row_to_attendance(row) for row in rows]
            
        finally:
            conn.close()
    
    def get_by_class(self, class_name: str, start_date: Optional[date] = None,
                    end_date: Optional[date] = None) -> List[Attendance]:
        """Retrieve attendance records for a class in date range
        
        Args:
            class_name: Class name to filter by
            start_date: Start of date range (inclusive), None for no lower bound
            end_date: End of date range (inclusive), None for no upper bound
            
        Returns:
            List of Attendance objects for the class
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            query = """
                SELECT id, nis, student_name, class_name, date, time, status
                FROM attendance
                WHERE class_name = ?
            """
            params = [class_name]
            
            if start_date is not None:
                query += " AND date >= ?"
                params.append(start_date.isoformat())
            
            if end_date is not None:
                query += " AND date <= ?"
                params.append(end_date.isoformat())
            
            query += " ORDER BY date DESC, time DESC"
            
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            return [self._row_to_attendance(row) for row in rows]
            
        finally:
            conn.close()
    
    def get_by_date_range(self, start_date: date, end_date: date) -> List[Attendance]:
        """Retrieve all attendance records in date range
        
        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            
        Returns:
            List of Attendance objects in the date range
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT id, nis, student_name, class_name, date, time, status
                FROM attendance
                WHERE date >= ? AND date <= ?
                ORDER BY date DESC, time DESC
            """, (start_date.isoformat(), end_date.isoformat()))
            
            rows = cursor.fetchall()
            return [self._row_to_attendance(row) for row in rows]
            
        finally:
            conn.close()
    
    def exists(self, nis: str, target_date: date) -> bool:
        """Check if attendance record exists for student on date
        
        Args:
            nis: Student identification number
            target_date: Date to check
            
        Returns:
            True if attendance exists, False otherwise
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT COUNT(*) as count
                FROM attendance
                WHERE nis = ? AND date = ?
            """, (nis, target_date.isoformat()))
            
            row = cursor.fetchone()
            return row['count'] > 0
            
        finally:
            conn.close()
    
    def delete(self, attendance_id: int) -> bool:
        """Delete attendance record
        
        Args:
            attendance_id: Attendance record ID
            
        Returns:
            True if successful, False if record not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                DELETE FROM attendance
                WHERE id = ?
            """, (attendance_id,))
            
            conn.commit()
            
            return cursor.rowcount > 0
            
        finally:
            conn.close()
    
    def export_to_csv(self, records: List[Attendance], filepath: str) -> bool:
        """Export attendance records to CSV file
        
        Args:
            records: List of Attendance objects to export
            filepath: Path to output CSV file
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Ensure directory exists
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['id', 'nis', 'student_name', 'class_name', 'date', 'time', 'status']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                
                for record in records:
                    writer.writerow(record.to_dict())
            
            return True
            
        except Exception as e:
            print(f"Error exporting to CSV: {e}")
            return False
    
    def _row_to_attendance(self, row: sqlite3.Row) -> Attendance:
        """Convert database row to Attendance object
        
        Args:
            row: SQLite row object
            
        Returns:
            Attendance object
        """
        return Attendance(
            id=row['id'],
            nis=row['nis'],
            student_name=row['student_name'],
            class_name=row['class_name'],
            date=date.fromisoformat(row['date']) if isinstance(row['date'], str) else row['date'],
            time=time.fromisoformat(row['time']) if isinstance(row['time'], str) else row['time'],
            status=row['status']
        )
