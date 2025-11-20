# Face Attendance System for School (FASS)

An automated student attendance system using face recognition technology.

## Project Structure

```
face_attendance/
├── dataset/              # Raw facial images organized by student
├── encodings/           # Serialized face encodings
├── logs/                # Attendance and system logs
├── database/            # SQLite database
├── static/              # Web assets for dashboard
│   ├── css/
│   └── js/
├── templates/           # HTML templates for dashboard
├── src/
│   ├── models/          # Data models
│   ├── repositories/    # Data access layer
│   ├── services/        # Business logic
│   ├── utils/           # Utility functions
│   └── ui/              # User interfaces
├── tests/               # Test files
├── config.yaml          # System configuration
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Installation

1. Install Python 3.8 or higher
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure the system by editing `config.yaml`
4. Initialize the database (after implementation)
5. Create an admin user (after implementation)

## Configuration

Edit `config.yaml` to customize:
- Camera settings (device ID, resolution, FPS)
- Recognition parameters (model type, confidence threshold)
- Database paths
- Security settings
- Performance tuning

## Usage

(To be added after implementation)

## Testing

Run tests with:
```bash
pytest tests/
```

Run with coverage:
```bash
pytest --cov=src tests/
```

## Requirements

See the full requirements document at `.kiro/specs/face-attendance-system/requirements.md`

## Design

See the full design document at `.kiro/specs/face-attendance-system/design.md`

## License

(To be determined)
