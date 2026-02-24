# Project Structure

This document explains the organization of the FASS project.

## Root Directory

The root directory contains only essential files for running the application:

```
face_attendance/
├── main.py                   # Main application entry point
├── create_user.py           # User creation utility
├── create_user.bat          # Batch wrapper for user creation
├── install_dependencies.bat  # Dependency installation
├── run.bat                   # Quick start script
├── config.yaml              # System configuration
├── requirements.txt         # Python dependencies
├── README.md                # Project overview
├── START_HERE.txt           # Quick start guide
└── .gitignore              # Git ignore rules
```

## Source Code (`src/`)

All application source code is organized in the `src/` directory:

```
src/
├── models/                  # Data models (Student, Attendance, User)
├── repositories/            # Data access layer (database operations)
├── services/                # Business logic (registration, recognition, etc.)
├── utils/                   # Utility functions (camera, face detection, etc.)
└── ui/                      # User interfaces (registration, recognition, dashboard)
```

### Models
Data classes representing entities:
- `student.py` - Student information
- `attendance.py` - Attendance records
- `user.py` - Dashboard users

### Repositories
Database access layer following repository pattern:
- `student_repository.py` - Student CRUD operations
- `attendance_repository.py` - Attendance CRUD operations
- `encoding_repository.py` - Face encoding storage
- `user_repository.py` - User management

### Services
Business logic and workflows:
- `registration_service.py` - Student registration workflow
- `recognition_service.py` - Face recognition and attendance
- `reporting_service.py` - Report generation
- `auth_service.py` - Authentication and authorization
- `attendance_logging_service.py` - Attendance logging

### Utils
Utility functions and helpers:
- `camera.py` - Camera management
- `face_utils.py` - Face detection and encoding
- `config.py` - Configuration management
- `security.py` - Security utilities
- `init_db.py` - Database initialization
- `backup_db.py` - Database backup
- `liveness_detection.py` - Anti-spoofing
- `adaptive_parameters.py` - Adaptive lighting

### UI
User interface modules:
- `registration_ui.py` - Student registration interface
- `recognition_ui.py` - Face recognition interface
- `dashboard_app.py` - Web dashboard (Flask)

## Documentation (`docs/`)

All documentation files are in the `docs/` directory:

```
docs/
├── README.md                # Documentation index
├── USER_MANUAL.md          # Complete user guide
├── QUICK_START.md          # Quick start guide
├── INSTALL_GUIDE.md        # Installation instructions
├── TROUBLESHOOTING.md      # Common issues and solutions
├── API.md                  # API documentation
├── PROJECT_STRUCTURE.md    # This file
└── ...                     # Other documentation files
```

## Utility Scripts (`scripts/`)

Maintenance and utility scripts:

```
scripts/
├── README.md               # Scripts documentation
├── check_*.py             # Health check scripts
├── verify_*.py            # Verification scripts
├── clean_*.py             # Cleanup scripts
├── reset_*.py             # Reset scripts
├── install_*.bat          # Installation scripts
└── ...                    # Other utility scripts
```

Common scripts:
- `health_check.py` - System health check
- `verify_encodings.py` - Encoding verification
- `check_encodings.py` - Check encoding status
- `clean_orphan_encodings.py` - Remove orphaned encodings
- `reset_system.py` - Reset system data

## Testing Tools (`tools/`)

Testing and debugging utilities:

```
tools/
├── README.md                      # Tools documentation
├── test_*.py                     # Test scripts
├── debug_*.py                    # Debug scripts
├── quick_test_detection.py       # Quick detection test
├── QUICK_TEST_DETECTION.bat      # Batch wrapper
├── TEST_RECOGNITION_NOW.bat      # Recognition test
└── ...                           # Other test tools
```

Quick test tools:
- `QUICK_TEST_DETECTION.bat` - 5-second detection test
- `TEST_DETECTION_NOW.bat` - Detection with preview
- `TEST_RECOGNITION_NOW.bat` - Recognition test

Numbered workflow tools:
- `1_RESET_ENCODINGS.bat` - Reset encodings
- `2_REGISTER_STUDENTS.bat` - Launch registration
- `3_TEST_RECOGNITION.bat` - Test recognition
- `4_CHECK_STUDENTS.bat` - Check students
- `5_TEST_RECOGNITION_DEBUG.bat` - Debug recognition

## Data Directories

### Dataset (`dataset/`)
Raw facial images organized by student:
```
dataset/
└── {NIS}_{Name}/
    ├── 001.jpg
    ├── 002.jpg
    └── ...
```

### Encodings (`encodings/`)
Serialized face encodings:
```
encodings/
└── encodings.pkl
```

### Database (`database/`)
SQLite database and backups:
```
database/
├── fass.db
└── backups/
    ├── fass_backup_YYYYMMDD_HHMMSS.db
    └── ...
```

### Logs (`logs/`)
System and attendance logs:
```
logs/
├── system.log
├── attendance_YYYY-MM-DD.csv
└── ...
```

## Web Assets

### Static Files (`static/`)
CSS, JavaScript, images:
```
static/
└── css/
    └── style.css
```

### Templates (`templates/`)
HTML templates for dashboard:
```
templates/
├── base.html
├── login.html
├── dashboard.html
├── attendance_history.html
└── reports.html
```

## Tests (`tests/`)

Unit and integration tests:
```
tests/
├── unit/
├── integration/
├── property/
└── ...
```

## Design Principles

### Separation of Concerns
- **Models**: Data structure only
- **Repositories**: Database access only
- **Services**: Business logic only
- **UI**: User interaction only

### Clean Architecture
- Dependencies point inward (UI → Services → Repositories → Models)
- Core business logic independent of frameworks
- Easy to test and maintain

### Professional Organization
- Source code in `src/`
- Documentation in `docs/`
- Utilities in `scripts/`
- Testing in `tools/`
- Clean root directory

## Benefits

1. **Easy Navigation**: Clear folder structure
2. **Professional**: Industry-standard organization
3. **Maintainable**: Separation of concerns
4. **Scalable**: Easy to add new features
5. **Testable**: Clear boundaries between components
6. **Clean Root**: Only essential files in root

## Migration Notes

If you have an older version with files in the root directory:

1. Documentation files moved to `docs/`
2. Test files moved to `tools/`
3. Utility scripts moved to `scripts/`
4. Source code remains in `src/`
5. Data directories unchanged

All functionality remains the same, only organization improved.
