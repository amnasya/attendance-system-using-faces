"""Flask dashboard application for attendance monitoring"""
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, jsonify
from functools import wraps
from datetime import date, datetime, timedelta
from typing import Optional
import os
from pathlib import Path

from src.services.auth_service import AuthService
from src.services.reporting_service import ReportingService
from src.repositories.student_repository import StudentRepository


app = Flask(__name__, 
            template_folder='../../templates',
            static_folder='../../static')

# Secret key for session management (should be in config in production)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')

# Initialize services
auth_service = AuthService()
reporting_service = ReportingService()
student_repository = StudentRepository()


def login_required(f):
    """Decorator to require authentication for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'session_token' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        
        # Validate session
        session_data = auth_service.validate_session(session['session_token'])
        if not session_data:
            session.clear()
            flash('Your session has expired. Please log in again.', 'warning')
            return redirect(url_for('login'))
        
        return f(*args, **kwargs)
    return decorated_function


def role_required(required_role: str):
    """Decorator to require specific role for routes"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'session_token' not in session:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))
            
            # Check permission
            if not auth_service.check_permission(session['session_token'], required_role):
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@app.route('/')
def index():
    """Redirect to dashboard or login"""
    if 'session_token' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Please enter both username and password.', 'danger')
            return render_template('login.html')
        
        # Attempt login
        session_token = auth_service.login(username, password)
        
        if session_token:
            session['session_token'] = session_token
            session['username'] = username
            flash(f'Welcome back, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
            return render_template('login.html')
    
    # GET request
    return render_template('login.html')


@app.route('/logout')
def logout():
    """Logout and clear session"""
    if 'session_token' in session:
        auth_service.logout(session['session_token'])
    
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard showing today's attendance"""
    # Get today's attendance
    today = date.today()
    attendance_records = reporting_service.get_daily_attendance(today)
    
    # Get user info
    session_data = auth_service.validate_session(session['session_token'])
    user_role = session_data['role'] if session_data else 'teacher'
    
    return render_template('dashboard.html',
                         attendance_records=attendance_records,
                         today=today,
                         user_role=user_role,
                         username=session.get('username', ''))


@app.route('/attendance/history')
@login_required
def attendance_history():
    """Attendance history page with search and filters"""
    # Get filter parameters
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    class_name = request.args.get('class_name', '').strip()
    student_name = request.args.get('student_name', '').strip()
    nis = request.args.get('nis', '').strip()
    
    # Default to last 7 days if no dates specified
    if not start_date_str:
        start_date = date.today() - timedelta(days=7)
    else:
        try:
            start_date = date.fromisoformat(start_date_str)
        except ValueError:
            start_date = date.today() - timedelta(days=7)
    
    if not end_date_str:
        end_date = date.today()
    else:
        try:
            end_date = date.fromisoformat(end_date_str)
        except ValueError:
            end_date = date.today()
    
    # Build filters
    filters = {
        'start_date': start_date,
        'end_date': end_date
    }
    
    if class_name:
        filters['class_name'] = class_name
    if student_name:
        filters['student_name'] = student_name
    if nis:
        filters['nis'] = nis
    
    # Search attendance
    attendance_records = reporting_service.search_attendance(filters)
    
    # Convert to dict for template
    records_dict = [record.to_dict() for record in attendance_records]
    
    # Get all classes for filter dropdown
    all_students = student_repository.get_all()
    all_classes = sorted(set(s.class_name for s in all_students))
    
    # Get user info
    session_data = auth_service.validate_session(session['session_token'])
    user_role = session_data['role'] if session_data else 'teacher'
    
    return render_template('attendance_history.html',
                         attendance_records=records_dict,
                         start_date=start_date,
                         end_date=end_date,
                         class_name=class_name,
                         student_name=student_name,
                         nis=nis,
                         all_classes=all_classes,
                         user_role=user_role,
                         username=session.get('username', ''))


@app.route('/reports')
@login_required
def reports():
    """Reports page with monthly statistics"""
    # Get parameters
    month_str = request.args.get('month')
    year_str = request.args.get('year')
    class_name = request.args.get('class_name', '').strip()
    
    # Default to current month
    if not month_str or not year_str:
        today = date.today()
        month = today.month
        year = today.year
    else:
        try:
            month = int(month_str)
            year = int(year_str)
        except ValueError:
            today = date.today()
            month = today.month
            year = today.year
    
    # Generate monthly report
    report_data = reporting_service.generate_monthly_report(month, year, class_name)
    
    # Get all classes for filter dropdown
    all_students = student_repository.get_all()
    all_classes = sorted(set(s.class_name for s in all_students))
    
    # Get user info
    session_data = auth_service.validate_session(session['session_token'])
    user_role = session_data['role'] if session_data else 'teacher'
    
    return render_template('reports.html',
                         report_data=report_data,
                         month=month,
                         year=year,
                         class_name=class_name,
                         all_classes=all_classes,
                         user_role=user_role,
                         username=session.get('username', ''))


@app.route('/reports/export')
@login_required
def export_report():
    """Export report data to CSV"""
    # Get parameters
    month_str = request.args.get('month')
    year_str = request.args.get('year')
    class_name = request.args.get('class_name', '').strip()
    
    # Default to current month
    if not month_str or not year_str:
        today = date.today()
        month = today.month
        year = today.year
    else:
        try:
            month = int(month_str)
            year = int(year_str)
        except ValueError:
            today = date.today()
            month = today.month
            year = today.year
    
    # Generate report
    report_data = reporting_service.generate_monthly_report(month, year, class_name)
    
    # Create export filename
    class_suffix = f"_{class_name}" if class_name else ""
    filename = f"attendance_report_{year}_{month:02d}{class_suffix}.csv"
    
    # Use absolute path for logs directory
    logs_dir = Path(__file__).parent.parent.parent / 'logs'
    logs_dir.mkdir(parents=True, exist_ok=True)
    filepath = logs_dir / filename
    
    # Export to CSV
    success = reporting_service.export_report(report_data, str(filepath))
    
    if success:
        return send_file(str(filepath), as_attachment=True, download_name=filename)
    else:
        flash('Error exporting report. Please try again.', 'danger')
        return redirect(url_for('reports'))


@app.route('/attendance/export')
@login_required
def export_attendance():
    """Export attendance history to CSV"""
    # Get filter parameters (same as attendance_history)
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    class_name = request.args.get('class_name', '').strip()
    student_name = request.args.get('student_name', '').strip()
    nis = request.args.get('nis', '').strip()
    
    # Parse dates
    if not start_date_str:
        start_date = date.today() - timedelta(days=7)
    else:
        try:
            start_date = date.fromisoformat(start_date_str)
        except ValueError:
            start_date = date.today() - timedelta(days=7)
    
    if not end_date_str:
        end_date = date.today()
    else:
        try:
            end_date = date.fromisoformat(end_date_str)
        except ValueError:
            end_date = date.today()
    
    # Build filters
    filters = {
        'start_date': start_date,
        'end_date': end_date
    }
    
    if class_name:
        filters['class_name'] = class_name
    if student_name:
        filters['student_name'] = student_name
    if nis:
        filters['nis'] = nis
    
    # Search attendance
    attendance_records = reporting_service.search_attendance(filters)
    
    # Convert to dict
    records_dict = [record.to_dict() for record in attendance_records]
    
    # Create export filename
    filename = f"attendance_export_{start_date}_{end_date}.csv"
    
    # Use absolute path for logs directory
    logs_dir = Path(__file__).parent.parent.parent / 'logs'
    logs_dir.mkdir(parents=True, exist_ok=True)
    filepath = logs_dir / filename
    
    # Export to CSV
    success = reporting_service.export_report(records_dict, str(filepath))
    
    if success:
        return send_file(str(filepath), as_attachment=True, download_name=filename)
    else:
        flash('Error exporting attendance data. Please try again.', 'danger')
        return redirect(url_for('attendance_history'))


@app.route('/api/dashboard/stats')
@login_required
def api_dashboard_stats():
    """API endpoint for dashboard statistics (for real-time updates)"""
    today = date.today()
    attendance_records = reporting_service.get_daily_attendance(today)
    
    return jsonify({
        'total_present': len(attendance_records),
        'last_updated': datetime.now().isoformat()
    })


def run_dashboard(host='127.0.0.1', port=5000, debug=False):
    """Run the Flask dashboard application
    
    Args:
        host: Host to bind to
        port: Port to bind to
        debug: Enable debug mode
    """
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run_dashboard(debug=True)
