"""Reporting service for attendance statistics and reports"""
import csv
from datetime import date, datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
from collections import defaultdict
import calendar

from src.models.attendance import Attendance
from src.models.student import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository


class ReportingService:
    """Service for generating attendance reports and statistics"""
    
    def __init__(self, 
                 attendance_repo: Optional[AttendanceRepository] = None,
                 student_repo: Optional[StudentRepository] = None):
        """Initialize reporting service
        
        Args:
            attendance_repo: AttendanceRepository instance (creates new if None)
            student_repo: StudentRepository instance (creates new if None)
        """
        self.attendance_repo = attendance_repo or AttendanceRepository()
        self.student_repo = student_repo or StudentRepository()
    
    def get_daily_attendance(self, target_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Get attendance summary for a specific date
        
        Args:
            target_date: Date to query (uses today if None)
            
        Returns:
            List of dictionaries containing attendance information
        """
        if target_date is None:
            target_date = date.today()
        
        records = self.attendance_repo.get_by_date(target_date)
        
        return [record.to_dict() for record in records]
    
    def search_attendance(self, filters: Dict[str, Any]) -> List[Attendance]:
        """Search attendance records with filters
        
        Args:
            filters: Dictionary containing filter criteria:
                - date: Specific date to filter by
                - start_date: Start of date range
                - end_date: End of date range
                - class_name: Class to filter by
                - student_name: Student name to filter by (partial match)
                - nis: Student NIS to filter by
                
        Returns:
            List of Attendance objects matching all specified criteria
        """
        # Start with all records in date range
        start_date = filters.get('start_date')
        end_date = filters.get('end_date')
        specific_date = filters.get('date')
        
        if specific_date:
            records = self.attendance_repo.get_by_date(specific_date)
        elif start_date and end_date:
            records = self.attendance_repo.get_by_date_range(start_date, end_date)
        elif start_date:
            # If only start_date, use today as end_date
            records = self.attendance_repo.get_by_date_range(start_date, date.today())
        elif end_date:
            # If only end_date, use a very early date as start
            records = self.attendance_repo.get_by_date_range(date(2000, 1, 1), end_date)
        else:
            # No date filter, get all records (not recommended for large datasets)
            records = self.attendance_repo.get_by_date_range(date(2000, 1, 1), date.today())
        
        # Apply additional filters
        if 'class_name' in filters and filters['class_name']:
            records = [r for r in records if r.class_name == filters['class_name']]
        
        if 'nis' in filters and filters['nis']:
            records = [r for r in records if r.nis == filters['nis']]
        
        if 'student_name' in filters and filters['student_name']:
            # Case-insensitive partial match
            search_name = filters['student_name'].lower()
            records = [r for r in records if search_name in r.student_name.lower()]
        
        return records
    
    def get_attendance_statistics(self, 
                                  start_date: date, 
                                  end_date: date,
                                  class_name: Optional[str] = None,
                                  nis: Optional[str] = None) -> Dict[str, Any]:
        """Calculate attendance statistics for date range
        
        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            class_name: Optional class filter
            nis: Optional student NIS filter
            
        Returns:
            Dictionary containing statistics:
                - total_days: Number of school days in range
                - total_present: Number of present records
                - total_absent: Number of absent days
                - attendance_percentage: Percentage of days present
                - by_student: Per-student statistics (if no NIS filter)
        """
        # Get attendance records
        if nis:
            records = self.attendance_repo.get_by_student(nis, start_date, end_date)
        elif class_name:
            records = self.attendance_repo.get_by_class(class_name, start_date, end_date)
        else:
            records = self.attendance_repo.get_by_date_range(start_date, end_date)
        
        # Calculate total school days in range
        total_days = (end_date - start_date).days + 1
        
        # Count present records
        present_records = [r for r in records if r.status == "Present"]
        total_present = len(present_records)
        
        # Calculate statistics
        if nis:
            # Single student statistics
            total_absent = total_days - total_present
            attendance_percentage = (total_present / total_days * 100) if total_days > 0 else 0.0
            
            return {
                'total_days': total_days,
                'total_present': total_present,
                'total_absent': total_absent,
                'attendance_percentage': round(attendance_percentage, 2)
            }
        else:
            # Multiple students - calculate per student
            student_stats = self._calculate_per_student_stats(records, start_date, end_date)
            
            return {
                'total_days': total_days,
                'total_records': len(records),
                'by_student': student_stats
            }
    
    def _calculate_per_student_stats(self, 
                                    records: List[Attendance],
                                    start_date: date,
                                    end_date: date) -> Dict[str, Dict[str, Any]]:
        """Calculate per-student statistics from attendance records
        
        Args:
            records: List of attendance records
            start_date: Start of date range
            end_date: End of date range
            
        Returns:
            Dictionary mapping NIS to student statistics
        """
        total_days = (end_date - start_date).days + 1
        
        # Group records by student
        by_student = defaultdict(list)
        for record in records:
            by_student[record.nis].append(record)
        
        # Calculate stats for each student
        student_stats = {}
        for nis, student_records in by_student.items():
            present_count = sum(1 for r in student_records if r.status == "Present")
            absent_count = total_days - present_count
            percentage = (present_count / total_days * 100) if total_days > 0 else 0.0
            
            # Get student info from first record
            first_record = student_records[0]
            
            student_stats[nis] = {
                'nis': nis,
                'name': first_record.student_name,
                'class_name': first_record.class_name,
                'total_present': present_count,
                'total_absent': absent_count,
                'attendance_percentage': round(percentage, 2)
            }
        
        return student_stats
    
    def generate_monthly_report(self, 
                               month: int, 
                               year: int,
                               class_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Generate monthly attendance report
        
        Args:
            month: Month number (1-12)
            year: Year
            class_name: Optional class filter
            
        Returns:
            List of dictionaries containing monthly statistics per student
        """
        # Get first and last day of month
        _, last_day = calendar.monthrange(year, month)
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)
        
        # Get all students (filtered by class if specified)
        all_students = self.student_repo.get_all()
        if class_name:
            all_students = [s for s in all_students if s.class_name == class_name]
        
        # Get attendance records for the month
        if class_name:
            records = self.attendance_repo.get_by_class(class_name, start_date, end_date)
        else:
            records = self.attendance_repo.get_by_date_range(start_date, end_date)
        
        # Group records by student
        by_student = defaultdict(list)
        for record in records:
            by_student[record.nis].append(record)
        
        # Calculate statistics for each student
        total_days = last_day
        report = []
        
        for student in all_students:
            student_records = by_student.get(student.nis, [])
            present_count = sum(1 for r in student_records if r.status == "Present")
            absent_count = total_days - present_count
            percentage = (present_count / total_days * 100) if total_days > 0 else 0.0
            
            report.append({
                'nis': student.nis,
                'name': student.name,
                'class_name': student.class_name,
                'total_present': present_count,
                'total_absent': absent_count,
                'attendance_percentage': round(percentage, 2)
            })
        
        return report
    
    def get_class_aggregation(self,
                             start_date: date,
                             end_date: date,
                             class_name: str) -> Dict[str, Any]:
        """Get aggregated statistics for a class
        
        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
            class_name: Class to aggregate
            
        Returns:
            Dictionary containing aggregated class statistics
        """
        # Get all students in the class
        all_students = self.student_repo.get_all()
        class_students = [s for s in all_students if s.class_name == class_name]
        
        if not class_students:
            return {
                'class_name': class_name,
                'total_students': 0,
                'total_days': 0,
                'total_present': 0,
                'total_absent': 0,
                'average_attendance_percentage': 0.0,
                'students': []
            }
        
        # Get attendance records for the class
        records = self.attendance_repo.get_by_class(class_name, start_date, end_date)
        
        # Calculate per-student stats
        total_days = (end_date - start_date).days + 1
        student_stats = self._calculate_per_student_stats(records, start_date, end_date)
        
        # Ensure all students are included (even those with no attendance)
        for student in class_students:
            if student.nis not in student_stats:
                student_stats[student.nis] = {
                    'nis': student.nis,
                    'name': student.name,
                    'class_name': student.class_name,
                    'total_present': 0,
                    'total_absent': total_days,
                    'attendance_percentage': 0.0
                }
        
        # Calculate class aggregates
        total_present = sum(s['total_present'] for s in student_stats.values())
        total_absent = sum(s['total_absent'] for s in student_stats.values())
        avg_percentage = sum(s['attendance_percentage'] for s in student_stats.values()) / len(student_stats) if student_stats else 0.0
        
        return {
            'class_name': class_name,
            'total_students': len(class_students),
            'total_days': total_days,
            'total_present': total_present,
            'total_absent': total_absent,
            'average_attendance_percentage': round(avg_percentage, 2),
            'students': list(student_stats.values())
        }
    
    def export_report(self, 
                     report_data: List[Dict[str, Any]], 
                     filepath: str,
                     include_fields: Optional[List[str]] = None) -> bool:
        """Export report data to CSV file
        
        Args:
            report_data: List of dictionaries containing report data
            filepath: Path to output CSV file
            include_fields: Optional list of fields to include (uses all if None)
            
        Returns:
            True if successful, False otherwise
        """
        if not report_data:
            return False
        
        try:
            # Ensure directory exists
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            # Determine fields to export
            if include_fields:
                fieldnames = include_fields
            else:
                # Use all fields from first record
                fieldnames = list(report_data[0].keys())
            
            # Write to CSV
            with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames, extrasaction='ignore')
                writer.writeheader()
                
                for row in report_data:
                    writer.writerow(row)
            
            return True
            
        except Exception as e:
            print(f"Error exporting report: {e}")
            return False
