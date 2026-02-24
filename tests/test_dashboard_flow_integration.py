"""Integration test for dashboard flow

Tests the complete workflow: login → view attendance → apply filters → export report
"""
import pytest
import tempfile
import sqlite3
from pathlib import Path
from datetime import date, time, datetime, timedelta
import csv

from src.ui.dashboard_app import app
from src.services.auth_service import AuthService
from src.services.reporting_service import ReportingService
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.user_repository import UserRepository
from src.models.attendance import Attendance
from src.models.student import Student
from src.models.user import User


@pytest.fixture
def test_db():
    """Create a temporary test database"""
    temp_dir = tempfile.mkdtemp()
    db_path = Path(temp_dir) / "test_dashboard_flow.db"
    
    # Initialize database
    conn = sqlite3.connect(str(db_path))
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
    
    conn.commit()
    conn.close()
    
    yield str(db_path)
    
    # Cleanup
    if db_path.exists():
        db_path.unlink()


@pytest.fixture
def client(test_db):
    """Create Flask test client with test database"""
    # Import here to avoid circular imports
    from src.ui import dashboard_app
    
    # Reinitialize services with test database
    dashboard_app.auth_service = AuthService(user_repository=UserRepository(db_path=test_db))
    dashboard_app.reporting_service = ReportingService(
        attendance_repo=AttendanceRepository(db_path=test_db),
        student_repo=StudentRepository(db_path=test_db)
    )
    dashboard_app.student_repository = StudentRepository(db_path=test_db)
    
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test-secret-key'
    
    with app.test_client() as client:
        yield client


@pytest.fixture
def setup_test_data(test_db):
    """Setup test data in database"""
    # Create repositories
    user_repo = UserRepository(db_path=test_db)
    student_repo = StudentRepository(db_path=test_db)
    attendance_repo = AttendanceRepository(db_path=test_db)
    auth_service = AuthService(user_repository=user_repo)
    
    # Create test user
    auth_service.register_user("testuser", "testpass123", "teacher")
    auth_service.register_user("admin", "adminpass123", "admin")
    
    # Create test students
    students = [
        Student(nis="12345", name="John Doe", class_name="10A"),
        Student(nis="67890", name="Jane Smith", class_name="10B"),
        Student(nis="11111", name="Bob Johnson", class_name="10A"),
    ]
    
    for student in students:
        student_repo.create(student)
    
    # Create attendance records for today
    today = date.today()
    attendance_records = [
        Attendance(nis="12345", student_name="John Doe", class_name="10A", 
                  date=today, time=time(8, 0, 0), status="Present"),
        Attendance(nis="67890", student_name="Jane Smith", class_name="10B", 
                  date=today, time=time(8, 15, 0), status="Present"),
    ]
    
    for record in attendance_records:
        attendance_repo.create(record)
    
    # Create attendance records for yesterday
    yesterday = today - timedelta(days=1)
    yesterday_records = [
        Attendance(nis="12345", student_name="John Doe", class_name="10A", 
                  date=yesterday, time=time(8, 5, 0), status="Present"),
        Attendance(nis="11111", student_name="Bob Johnson", class_name="10A", 
                  date=yesterday, time=time(8, 10, 0), status="Present"),
    ]
    
    for record in yesterday_records:
        attendance_repo.create(record)
    
    return {
        'users': [('testuser', 'testpass123'), ('admin', 'adminpass123')],
        'students': students,
        'today_attendance': attendance_records,
        'yesterday_attendance': yesterday_records
    }


class TestDashboardFlowIntegration:
    """Integration tests for complete dashboard workflow"""
    
    def test_complete_dashboard_flow(self, client, test_db, setup_test_data):
        """
        Test complete workflow: login → view attendance → apply filters → export report
        """
        # Step 1: Login
        response = client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'dashboard' in response.data
        
        # Step 2: View dashboard (today's attendance)
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        assert b'Jane Smith' in response.data
        assert b'10A' in response.data
        assert b'10B' in response.data
        
        # Step 3: View attendance history with filters
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        response = client.get(f'/attendance/history?start_date={yesterday}&end_date={today}&class_name=10A')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        # Jane Smith should not appear (she's in 10B)
        assert b'Jane Smith' not in response.data
        
        # Step 4: Export attendance data
        response = client.get(f'/attendance/export?start_date={yesterday}&end_date={today}')
        assert response.status_code == 200
        # Content-Type can be either text/csv or application/vnd.ms-excel depending on system
        assert 'csv' in response.headers['Content-Type'] or 'excel' in response.headers['Content-Type']
        
        # Verify CSV content
        csv_content = response.data.decode('utf-8')
        assert 'John Doe' in csv_content
        assert 'Jane Smith' in csv_content
        assert 'Bob Johnson' in csv_content
        
        # Step 5: View reports page
        response = client.get(f'/reports?month={today.month}&year={today.year}')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        assert b'Jane Smith' in response.data
        
        # Step 6: Logout
        response = client.get('/logout', follow_redirects=True)
        assert response.status_code == 200
        assert b'Login' in response.data or b'login' in response.data
    
    def test_authentication_required(self, client):
        """Test that authentication is required for protected routes"""
        # Try to access dashboard without login
        response = client.get('/dashboard', follow_redirects=True)
        assert response.status_code == 200
        assert b'Login' in response.data or b'login' in response.data
        
        # Try to access attendance history without login
        response = client.get('/attendance/history', follow_redirects=True)
        assert response.status_code == 200
        assert b'Login' in response.data or b'login' in response.data
        
        # Try to access reports without login
        response = client.get('/reports', follow_redirects=True)
        assert response.status_code == 200
        assert b'Login' in response.data or b'login' in response.data
    
    def test_invalid_login(self, client, setup_test_data):
        """Test login with invalid credentials"""
        response = client.post('/login', data={
            'username': 'testuser',
            'password': 'wrongpassword'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Invalid' in response.data or b'invalid' in response.data
    
    def test_filter_by_class(self, client, test_db, setup_test_data):
        """Test filtering attendance by class"""
        # Login first
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Filter by class 10A
        today = date.today()
        response = client.get(f'/attendance/history?start_date={today}&end_date={today}&class_name=10A')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        assert b'Jane Smith' not in response.data  # She's in 10B
    
    def test_filter_by_student_name(self, client, test_db, setup_test_data):
        """Test filtering attendance by student name"""
        # Login first
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Filter by student name
        today = date.today()
        response = client.get(f'/attendance/history?start_date={today}&end_date={today}&student_name=John')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        assert b'Jane Smith' not in response.data
    
    def test_filter_by_date_range(self, client, test_db, setup_test_data):
        """Test filtering attendance by date range"""
        # Login first
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Filter by today only
        today = date.today()
        response = client.get(f'/attendance/history?start_date={today}&end_date={today}')
        assert response.status_code == 200
        assert b'John Doe' in response.data
        assert b'Jane Smith' in response.data
        # Bob Johnson should not appear (he only has attendance yesterday)
        assert b'Bob Johnson' not in response.data
    
    def test_monthly_report_generation(self, client, test_db, setup_test_data):
        """Test monthly report generation"""
        # Login first
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Generate monthly report
        today = date.today()
        response = client.get(f'/reports?month={today.month}&year={today.year}')
        assert response.status_code == 200
        
        # Should show all students (even those without attendance)
        assert b'John Doe' in response.data
        assert b'Jane Smith' in response.data
        assert b'Bob Johnson' in response.data
    
    def test_export_monthly_report(self, client, test_db, setup_test_data):
        """Test exporting monthly report to CSV"""
        # Login first
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Export monthly report
        today = date.today()
        response = client.get(f'/reports/export?month={today.month}&year={today.year}')
        assert response.status_code == 200
        # Content-Type can be either text/csv or application/vnd.ms-excel depending on system
        assert 'csv' in response.headers['Content-Type'] or 'excel' in response.headers['Content-Type']
        
        # Verify CSV content
        csv_content = response.data.decode('utf-8')
        assert 'nis' in csv_content.lower()
        assert 'name' in csv_content.lower()
        assert 'John Doe' in csv_content
    
    def test_session_persistence(self, client, setup_test_data):
        """Test that session persists across requests"""
        # Login
        client.post('/login', data={
            'username': 'testuser',
            'password': 'testpass123'
        })
        
        # Access multiple pages without re-login
        response1 = client.get('/dashboard')
        assert response1.status_code == 200
        
        response2 = client.get('/attendance/history')
        assert response2.status_code == 200
        
        response3 = client.get('/reports')
        assert response3.status_code == 200
    
    def test_empty_dashboard(self, client, test_db):
        """Test dashboard with no attendance records"""
        # Create user without attendance data
        user_repo = UserRepository(db_path=test_db)
        auth_service = AuthService(user_repository=user_repo)
        auth_service.register_user("emptyuser", "pass123", "teacher")
        
        # Login
        client.post('/login', data={
            'username': 'emptyuser',
            'password': 'pass123'
        })
        
        # View dashboard
        response = client.get('/dashboard')
        assert response.status_code == 200
        # Should handle empty state gracefully
        assert b'No attendance' in response.data or b'0' in response.data


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
