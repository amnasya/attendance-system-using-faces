# Face Attendance System for School (FASS)

An automated student attendance system using face recognition technology to improve efficiency, accuracy, and security in recording student presence.

## Table of Contents

- [Features](#features)
- [System Requirements](#system-requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Configuration](#configuration)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)
- [License](#license)

## Features

- **Automated Face Recognition**: Real-time face detection and identification
- **Student Registration**: Easy registration with facial image capture
- **Attendance Logging**: Automatic attendance recording with timestamps
- **Web Dashboard**: Monitor attendance, view reports, and export data
- **Security Features**: Data encryption, authentication, and authorization
- **Liveness Detection**: Prevents spoofing with photos or videos
- **Duplicate Prevention**: One attendance record per student per day
- **Reporting**: Daily summaries, monthly statistics, and CSV exports
- **Multi-face Processing**: Handles multiple students simultaneously
- **Adaptive Parameters**: Adjusts to varying lighting conditions

## System Requirements

### Minimum Requirements

- **Operating System**: Windows 10, macOS 10.14, or Ubuntu 18.04+
- **CPU**: Intel i5 or equivalent (2.5 GHz+)
- **RAM**: 8GB
- **Camera**: 720p webcam (USB or built-in)
- **Storage**: 10GB free space
- **Python**: 3.8 or higher

### Recommended Requirements

- **CPU**: Intel i7 or equivalent (3.0 GHz+)
- **RAM**: 16GB
- **Camera**: 1080p webcam
- **Storage**: 20GB free space
- **GPU**: NVIDIA GPU with CUDA support (optional, for faster processing)

### Software Dependencies

- Python 3.8+
- CMake (for building dlib)
- C++ compiler (Visual Studio on Windows, GCC on Linux, Xcode on macOS)
- pip (Python package manager)

## Installation

### Step 1: Install System Dependencies

**Windows:**
```bash
# Install Visual Studio Build Tools
# Download from: https://visualstudio.microsoft.com/downloads/
# Select "Desktop development with C++"

# Install CMake
# Download from: https://cmake.org/download/
```

**macOS:**
```bash
# Install Xcode Command Line Tools
xcode-select --install

# Install CMake using Homebrew
brew install cmake
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install build-essential cmake
sudo apt-get install python3-dev python3-pip
```

### Step 2: Clone or Download the Project

```bash
git clone <repository-url>
cd face_attendance
```

### Step 3: Create Virtual Environment (Recommended)

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### Step 4: Install Python Dependencies

```bash
pip install -r requirements.txt
```

**Note**: Installing `dlib` and `face_recognition` may take several minutes as they compile from source.

### Step 5: Initialize the Database

```bash
python -m src.utils.init_db
```

This creates the SQLite database with the required schema.

### Step 6: Create Admin User

```bash
python create_user.py
```

Follow the prompts to create an administrator account for the dashboard.

### Step 7: Configure the System

Edit `config.yaml` to customize settings (see [Configuration](#configuration) section).

### Step 8: Verify Installation

```bash
python scripts/health_check.py
```

This checks camera availability, database connectivity, and system health.

## Quick Start

### 1. Register Students

```bash
python main.py --register
```

- Enter student name, NIS (ID), and class
- Position student in front of camera
- Click "Capture" to take 10 facial images
- System generates and stores face encodings

### 2. Start Recognition

```bash
python main.py --recognize
```

- Camera feed displays with face detection
- Students are automatically recognized
- Attendance is recorded with timestamps
- Press 'q' to quit

### 3. View Dashboard

```bash
python main.py --dashboard
```

- Open browser to `http://127.0.0.1:5000`
- Login with admin credentials
- View today's attendance
- Generate reports and export data

## Usage

### Main Application Menu

Run the main application:

```bash
python main.py
```

Interactive menu options:
1. **Student Registration** - Register new students
2. **Face Recognition** - Start attendance recognition
3. **Web Dashboard** - Launch web interface
4. **Create User** - Create dashboard users
5. **System Health Check** - Verify system status
6. **Exit** - Close application

### Command-Line Arguments

```bash
# Launch specific module directly
python main.py --register      # Registration module
python main.py --recognize     # Recognition module
python main.py --dashboard     # Web dashboard
python main.py --create-user   # User creation utility
python main.py --health-check  # System health check
```

### Registration Module

**Purpose**: Register students with facial data

**Steps**:
1. Launch registration: `python main.py --register`
2. Enter student information:
   - Name (required)
   - NIS/Student ID (required, unique)
   - Class (required)
3. Position student in front of camera
4. Click "Capture Images" button
5. System captures 10 images automatically
6. Wait for encoding generation (5-10 seconds)
7. Confirmation message appears on success

**Features**:
- Live camera preview
- Image quality validation
- Progress indicator during capture
- Student list view with search
- Update existing student data
- Delete student records
- Re-registration capability

### Recognition Module

**Purpose**: Real-time face recognition and attendance recording

**Steps**:
1. Launch recognition: `python main.py --recognize`
2. Camera feed displays automatically
3. Stand in front of camera
4. System detects and recognizes faces
5. Attendance recorded automatically
6. Press 'q' to quit

**On-Screen Display**:
- Green box: Recognized student (shows name and NIS)
- Red box: Unknown face
- Yellow box: Duplicate attendance (already recorded today)
- Quality warnings for poor lighting or blur

**Features**:
- Real-time face detection
- Multiple face processing
- Duplicate prevention
- Liveness detection
- Quality warnings
- Automatic attendance logging

### Web Dashboard

**Purpose**: View attendance data, generate reports, manage system

**Access**:
1. Launch dashboard: `python main.py --dashboard`
2. Open browser: `http://127.0.0.1:5000`
3. Login with credentials

**Pages**:

**Dashboard (Home)**:
- Today's attendance list
- Real-time updates
- Student count summary
- Quick statistics

**Attendance History**:
- Search by date range
- Filter by class
- Filter by student name
- Sort by any column
- Export to CSV

**Reports**:
- Monthly statistics
- Attendance percentage
- Class-level aggregation
- Present/absent counts
- Export reports to CSV

**Features**:
- Responsive design
- Real-time updates
- Advanced filtering
- CSV export
- Role-based access (teacher/admin)

### Utility Scripts

**Create User**:
```bash
python create_user.py
```
Create dashboard users (admin or teacher role)

**Verify Encodings**:
```bash
python verify_encodings.py
```
Check encoding file integrity and health

**Health Check**:
```bash
python health_check.py
```
Comprehensive system health report

**Database Backup**:
```bash
python -m src.utils.backup_db
```
Manual database backup

## Configuration

The `config.yaml` file contains all system settings. Key sections:

### Camera Settings

```yaml
camera:
  device_id: 0              # Camera index (0 = default camera)
  resolution: [1280, 720]   # Width x Height in pixels
  fps: 30                   # Frames per second
```

**Common device_id values**:
- `0`: Built-in/default camera
- `1`, `2`, etc.: External USB cameras

### Recognition Settings

```yaml
recognition:
  model: "hog"                    # "hog" (CPU, faster) or "cnn" (GPU, accurate)
  tolerance: 0.6                  # 0.0-1.0, lower = stricter
  confidence_threshold: 0.9       # Minimum confidence (0.0-1.0)
  process_every_n_frames: 2       # Process every Nth frame
  num_jitters: 1                  # Re-sampling count (1-10)
  use_liveness: true              # Enable liveness detection
  use_adaptive: true              # Adaptive lighting adjustment
```

**Model Selection**:
- `hog`: Faster, works on CPU, good for most cases
- `cnn`: More accurate, requires GPU, slower on CPU

**Tolerance**: Lower values = stricter matching
- `0.4`: Very strict (may miss some matches)
- `0.6`: Balanced (recommended)
- `0.8`: Lenient (may have false positives)

### Database Settings

```yaml
database:
  path: "database/fass.db"
  backup_enabled: true
  backup_interval_hours: 24
  backup_path: "database/backups/"
```

### Security Settings

```yaml
security:
  session_timeout_minutes: 30
  max_login_attempts: 5
  lockout_duration_minutes: 15
  password_hash_rounds: 12
```

### Performance Settings

```yaml
performance:
  encoding_cache_size: 1000           # Max encodings in memory
  student_cache_ttl_seconds: 300      # Cache lifetime
  dashboard_cache_ttl_seconds: 300
```

**For detailed configuration options, see the comments in `config.yaml`.**

## Project Structure

```
face_attendance/
├── src/                       # Source code
│   ├── models/               # Data models
│   │   ├── student.py
│   │   ├── attendance.py
│   │   └── user.py
│   ├── repositories/         # Data access layer
│   │   ├── student_repository.py
│   │   ├── attendance_repository.py
│   │   ├── encoding_repository.py
│   │   └── user_repository.py
│   ├── services/             # Business logic
│   │   ├── registration_service.py
│   │   ├── recognition_service.py
│   │   ├── reporting_service.py
│   │   ├── auth_service.py
│   │   └── attendance_logging_service.py
│   ├── utils/                # Utility functions
│   │   ├── camera.py
│   │   ├── face_utils.py
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── init_db.py
│   │   ├── backup_db.py
│   │   ├── liveness_detection.py
│   │   └── adaptive_parameters.py
│   └── ui/                   # User interfaces
│       ├── registration_ui.py
│       ├── recognition_ui.py
│       └── dashboard_app.py
├── tests/                     # Unit and integration tests
├── docs/                      # Documentation files
│   ├── USER_MANUAL.md
│   ├── TROUBLESHOOTING.md
│   ├── API.md
│   └── ...
├── scripts/                   # Utility scripts
│   ├── check_*.py            # Health check scripts
│   ├── verify_*.py           # Verification scripts
│   ├── install_*.bat         # Installation scripts
│   └── ...
├── tools/                     # Testing and debugging tools
│   ├── test_*.py             # Test scripts
│   ├── debug_*.py            # Debug scripts
│   └── ...
├── static/                    # Web assets for dashboard
│   └── css/
│       └── style.css
├── templates/                 # HTML templates for dashboard
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   └── ...
├── dataset/                   # Raw facial images (organized by student)
│   └── {NIS}_{Name}/         # One folder per student
├── encodings/                 # Serialized face encodings
│   └── encodings.pkl
├── database/                  # SQLite database
│   ├── fass.db
│   └── backups/
├── logs/                      # System and attendance logs
├── config.yaml               # System configuration
├── requirements.txt          # Python dependencies
├── main.py                   # Application entry point
├── create_user.py           # User creation utility
├── create_user.bat          # Batch wrapper for user creation
├── install_dependencies.bat  # Dependency installation script
├── run.bat                   # Quick start script
└── README.md                # This file
```

## Testing

### Run All Tests

```bash
pytest tests/
```

### Run with Coverage

```bash
pytest --cov=src tests/
```

### Run Specific Test Categories

```bash
# Property-based tests only
pytest tests/ -k "property"

# Unit tests only
pytest tests/ -k "unit"

# Integration tests only
pytest tests/ -k "integration"
```

### Test Statistics

- **Total Tests**: 411
- **Property-Based Tests**: 32 (covering all correctness properties)
- **Unit Tests**: 350+
- **Integration Tests**: 25+
- **Code Coverage**: 85%+

## Documentation

All documentation files are located in the `docs/` folder:

- **[docs/USER_MANUAL.md](docs/USER_MANUAL.md)**: Complete user guide with workflows
- **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**: Common issues and solutions
- **[docs/API.md](docs/API.md)**: Service and repository API documentation
- **[docs/QUICK_START.md](docs/QUICK_START.md)**: Quick start guide
- **[docs/INSTALL_GUIDE.md](docs/INSTALL_GUIDE.md)**: Detailed installation instructions

Additional resources:
- **scripts/**: Utility scripts for maintenance (see `scripts/README.md`)
- **tools/**: Testing and debugging tools (see `tools/README.md`)

## Troubleshooting

For common issues and solutions, see **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**.

Quick fixes:
- **Camera not found**: Check device_id in config.yaml
- **Low accuracy**: Adjust tolerance and lighting conditions
- **Database errors**: Run `python -m src.utils.init_db` to reinitialize
- **Import errors**: Reinstall dependencies with `pip install -r requirements.txt`

For testing and debugging tools, see the `tools/` folder.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- OpenCV for computer vision capabilities
- face_recognition library for face detection and recognition
- Flask for web dashboard framework
- All contributors and users of this system
