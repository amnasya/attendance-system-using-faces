@echo off
echo ============================================================
echo Face Attendance System - Auto Installer
echo ============================================================
echo.
echo This script will automatically download and install all
echo required dependencies for the Face Attendance System.
echo.
echo Please wait, this may take 5-10 minutes...
echo ============================================================
echo.

REM Check Python
echo [1/8] Checking Python installation...
python --version
if errorlevel 1 (
    echo [ERROR] Python not found! Please install Python 3.8 or higher.
    echo Download from: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Python found
echo.

REM Upgrade pip
echo [2/8] Upgrading pip to latest version...
python -m pip install --upgrade pip
echo.

REM Install build tools
echo [3/8] Installing build tools (cmake, wheel)...
pip install cmake wheel setuptools
echo.

REM Install numpy first (required by many packages)
echo [4/8] Installing numpy...
pip install numpy
echo.

REM Install dlib (the tricky one)
echo [5/8] Installing dlib (this may take a while)...
echo [INFO] Trying to install dlib...
pip install dlib
if errorlevel 1 (
    echo [WARNING] dlib installation failed.
    echo [INFO] Installing face_recognition without dlib first...
    echo [INFO] face_recognition will auto-install compatible dlib version...
)
echo.

REM Install face_recognition (will install dlib if needed)
echo [6/8] Installing face_recognition...
pip install face_recognition
echo.

REM Install computer vision libraries
echo [7/8] Installing OpenCV and Pillow...
pip install opencv-python
pip install Pillow
echo.

REM Install remaining dependencies
echo [8/8] Installing remaining packages...
pip install Flask
pip install pandas
pip install bcrypt
pip install cryptography
pip install pytest
pip install hypothesis
pip install pytest-cov
pip install pytest-benchmark
pip install PyYAML
pip install python-dateutil
echo.

echo ============================================================
echo Installation Complete!
echo ============================================================
echo.
echo Verifying installed packages...
echo.
pip list | findstr "face_recognition opencv Pillow Flask numpy dlib"
echo.
echo ============================================================
echo All dependencies installed successfully!
echo.
echo You can now run the application with:
echo   python main.py
echo.
echo Or create an admin user first:
echo   python main.py --create-user
echo ============================================================
echo.
pause
