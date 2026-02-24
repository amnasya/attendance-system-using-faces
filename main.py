#!/usr/bin/env python3
"""
Face Attendance System for School (FASS)
Main application entry point

This module provides the main entry point for the FASS application with:
- Interactive menu for launching different modules
- Command-line arguments for different modes
- System initialization checks
- Graceful shutdown handling
"""

import sys
import os
import argparse
import signal
import logging
from pathlib import Path
from typing import Optional, NoReturn

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

# Ensure logs directory exists
os.makedirs('logs', exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/system.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Modules will be imported lazily when needed to avoid dependency issues


class FassApplication:
    """Main FASS application controller"""
    
    def __init__(self):
        """Initialize FASS application"""
        self.running = True
        self.setup_signal_handlers()
        
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals (Ctrl+C, SIGTERM)"""
        print("\n\nShutdown signal received. Cleaning up...")
        logger.info(f"Received signal {signum}, initiating graceful shutdown")
        self.running = False
        sys.exit(0)
    
    def check_system_initialization(self) -> dict:
        """
        Check system initialization status
        
        Returns:
            Dictionary with status of each component
        """
        status = {
            'database': False,
            'camera': False,
            'encodings': False,
            'users': False,
            'directories': False
        }
        
        # Check database
        try:
            # Direct import to avoid circular dependencies
            import importlib.util
            spec = importlib.util.spec_from_file_location("init_db", 
                                                          Path(__file__).parent / "src" / "utils" / "init_db.py")
            init_db_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(init_db_module)
            
            db_path = init_db_module.get_db_path()
            if os.path.exists(db_path):
                status['database'] = init_db_module.verify_database(db_path)
            else:
                logger.warning("Database not found")
        except ImportError as e:
            logger.warning(f"Cannot check database (missing dependencies): {e}")
        except Exception as e:
            logger.error(f"Error checking database: {e}")
        
        # Check camera availability
        try:
            # Direct import to avoid circular dependencies
            import importlib.util
            spec = importlib.util.spec_from_file_location("camera", 
                                                          Path(__file__).parent / "src" / "utils" / "camera.py")
            camera_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(camera_module)
            
            camera = camera_module.CameraManager()
            if camera.initialize():
                status['camera'] = True
                camera.release()
            else:
                logger.warning("Camera not available")
        except ImportError as e:
            logger.warning(f"Cannot check camera (missing dependencies): {e}")
        except Exception as e:
            logger.error(f"Error checking camera: {e}")
        
        # Check encodings
        try:
            # Check if encodings file exists
            encodings_path = Path(__file__).parent / "encodings" / "encodings.pkl"
            status['encodings'] = encodings_path.exists() and encodings_path.stat().st_size > 0
            if not status['encodings']:
                logger.warning("No face encodings found. Register students first.")
        except ImportError as e:
            logger.warning(f"Cannot check encodings (missing dependencies): {e}")
        except Exception as e:
            logger.error(f"Error checking encodings: {e}")
        
        # Check users
        try:
            # Direct import to avoid circular dependencies
            import importlib.util
            spec = importlib.util.spec_from_file_location("user_repository", 
                                                          Path(__file__).parent / "src" / "repositories" / "user_repository.py")
            user_repo_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(user_repo_module)
            
            user_repo = user_repo_module.UserRepository()
            users = user_repo.get_all_users()
            status['users'] = len(users) > 0
            if not status['users']:
                logger.warning("No users found. Create admin user first.")
        except ImportError as e:
            logger.warning(f"Cannot check users (missing dependencies): {e}")
        except Exception as e:
            logger.error(f"Error checking users: {e}")
        
        # Check required directories
        try:
            required_dirs = ['dataset', 'encodings', 'logs', 'database']
            all_exist = all(os.path.exists(d) for d in required_dirs)
            status['directories'] = all_exist
            if not all_exist:
                logger.warning("Some required directories are missing")
        except Exception as e:
            logger.error(f"Error checking directories: {e}")
        
        return status
    
    def display_system_status(self, status: dict):
        """
        Display system status
        
        Args:
            status: Status dictionary from check_system_initialization
        """
        print("\n" + "=" * 60)
        print("FASS - System Status")
        print("=" * 60)
        
        def status_icon(is_ok: bool) -> str:
            return "[OK]" if is_ok else "[X]"
        
        print(f"  {status_icon(status['database'])} Database: {'OK' if status['database'] else 'NOT INITIALIZED'}")
        print(f"  {status_icon(status['camera'])} Camera: {'Available' if status['camera'] else 'Not Available'}")
        print(f"  {status_icon(status['encodings'])} Face Encodings: {'Loaded' if status['encodings'] else 'None Found'}")
        print(f"  {status_icon(status['users'])} Users: {'Configured' if status['users'] else 'None Found'}")
        print(f"  {status_icon(status['directories'])} Directories: {'OK' if status['directories'] else 'Missing'}")
        print("=" * 60)
        
        # Display warnings
        if not status['database']:
            print("\n[!] Database not initialized. Run: python main.py --init-db")
        if not status['users']:
            print("[!] No users found. Create admin user: python main.py --create-user")
        if not status['encodings']:
            print("[!] No students registered. Use registration module to add students.")
        if not status['camera']:
            print("[!] Camera not available. Check camera connection.")
        
        print()
    
    def initialize_database(self):
        """Initialize database"""
        print("\n" + "=" * 60)
        print("Database Initialization")
        print("=" * 60)
        
        try:
            # Direct import to avoid circular dependencies
            import importlib.util
            spec = importlib.util.spec_from_file_location("init_db", 
                                                          Path(__file__).parent / "src" / "utils" / "init_db.py")
            init_db_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(init_db_module)
            
            init_db_module.create_database()
            print("\n[OK] Database initialized successfully!")
        except ImportError as e:
            print(f"\n[X] Error: Missing required dependencies")
            print(f"Please install dependencies: pip install -r requirements.txt")
            logger.error(f"Database initialization failed (missing dependencies): {e}")
        except Exception as e:
            print(f"\n[X] Error initializing database: {e}")
            logger.error(f"Database initialization failed: {e}")
    
    def create_user(self):
        """Create user using create_user.py script"""
        print("\n" + "=" * 60)
        print("User Creation")
        print("=" * 60)
        
        try:
            # Import and run create_user module
            from create_user import create_user
            create_user()
        except Exception as e:
            print(f"\n[X] Error creating user: {e}")
            logger.error(f"User creation failed: {e}")
    
    def backup_database(self):
        """Create database backup"""
        print("\n" + "=" * 60)
        print("Database Backup")
        print("=" * 60)
        
        try:
            # Import backup module directly to avoid dependency issues
            import importlib.util
            backup_path = Path(__file__).parent / "src" / "utils" / "backup_db.py"
            spec = importlib.util.spec_from_file_location("backup_db", backup_path)
            backup_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(backup_module)
            
            backup_module.create_backup(verify=True)
        except Exception as e:
            print(f"\n[X] Error creating backup: {e}")
            logger.error(f"Database backup failed: {e}")
    
    def list_backups(self):
        """List available backups"""
        try:
            # Import backup module directly to avoid dependency issues
            import importlib.util
            backup_path = Path(__file__).parent / "src" / "utils" / "backup_db.py"
            spec = importlib.util.spec_from_file_location("backup_db", backup_path)
            backup_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(backup_module)
            
            backup_module.list_backups()
        except Exception as e:
            print(f"\n[X] Error listing backups: {e}")
            logger.error(f"Backup listing failed: {e}")
    
    def launch_registration(self):
        """Launch registration UI"""
        print("\nLaunching Registration Module...")
        logger.info("Starting registration module")
        
        try:
            from src.ui.registration_ui import RegistrationUI
            ui = RegistrationUI()
            ui.run()
        except KeyboardInterrupt:
            print("\nRegistration module stopped by user")
            logger.info("Registration module interrupted by user")
        except Exception as e:
            print(f"\n[X] Error launching registration module: {e}")
            logger.error(f"Registration module error: {e}")
    
    def launch_recognition(self):
        """Launch recognition UI"""
        print("\nLaunching Recognition Module...")
        logger.info("Starting recognition module")
        
        # Check prerequisites
        status = self.check_system_initialization()
        if not status['encodings']:
            print("\n[X] Cannot start recognition: No face encodings found")
            print("Please register students first using the registration module")
            return
        
        if not status['camera']:
            print("\n[X] Cannot start recognition: Camera not available")
            print("Please check camera connection and try again")
            return
        
        try:
            from src.ui.recognition_ui import RecognitionUI
            ui = RecognitionUI()
            ui.run()
        except KeyboardInterrupt:
            print("\nRecognition module stopped by user")
            logger.info("Recognition module interrupted by user")
        except Exception as e:
            print(f"\n[X] Error launching recognition module: {e}")
            logger.error(f"Recognition module error: {e}")
    
    def launch_dashboard(self):
        """Launch web dashboard"""
        print("\nLaunching Dashboard...")
        logger.info("Starting dashboard")
        
        # Check prerequisites
        status = self.check_system_initialization()
        if not status['users']:
            print("\n[X] Cannot start dashboard: No users found")
            print("Please create an admin user first: python main.py --create-user")
            return
        
        try:
            from src.ui.dashboard_app import run_dashboard
            from src.utils.config import config
            
            host = config.get('dashboard.host', '127.0.0.1')
            port = config.get('dashboard.port', 5000)
            debug = config.get('dashboard.debug', False)
            
            print(f"\nDashboard starting at http://{host}:{port}")
            print("Press Ctrl+C to stop the dashboard")
            
            run_dashboard(host=host, port=port, debug=debug)
        except KeyboardInterrupt:
            print("\nDashboard stopped by user")
            logger.info("Dashboard interrupted by user")
        except Exception as e:
            print(f"\n[X] Error launching dashboard: {e}")
            logger.error(f"Dashboard error: {e}")
    
    def show_menu(self):
        """Display interactive menu"""
        print("\n" + "=" * 60)
        print("FASS - Face Attendance System for School")
        print("=" * 60)
        print("\nAvailable Modules:")
        print("  1. Registration - Register new students with facial data")
        print("  2. Recognition - Real-time face recognition and attendance")
        print("  3. Dashboard - Web-based attendance monitoring")
        print("  4. Create User - Create admin or teacher user")
        print("  5. System Status - Check system initialization")
        print("  6. Backup Database - Create database backup")
        print("  7. List Backups - View available backups")
        print("  8. Exit")
        print("=" * 60)
    
    def run_interactive(self):
        """Run interactive menu"""
        # Check system status on startup
        status = self.check_system_initialization()
        self.display_system_status(status)
        
        while self.running:
            try:
                self.show_menu()
                choice = input("\nEnter your choice (1-8): ").strip()
                
                if choice == '1':
                    self.launch_registration()
                elif choice == '2':
                    self.launch_recognition()
                elif choice == '3':
                    self.launch_dashboard()
                elif choice == '4':
                    self.create_user()
                elif choice == '5':
                    status = self.check_system_initialization()
                    self.display_system_status(status)
                elif choice == '6':
                    self.backup_database()
                elif choice == '7':
                    self.list_backups()
                elif choice == '8':
                    print("\nGoodbye!")
                    logger.info("Application exited normally")
                    break
                else:
                    print("\n[X] Invalid choice. Please enter 1-8")
            
            except KeyboardInterrupt:
                print("\n\nExiting...")
                logger.info("Application interrupted by user")
                break
            except Exception as e:
                print(f"\n[X] Error: {e}")
                logger.error(f"Menu error: {e}")


def main():
    """Main entry point"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Face Attendance System for School (FASS)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    # Interactive menu
  python main.py --register         # Launch registration module
  python main.py --recognize        # Launch recognition module
  python main.py --dashboard        # Launch web dashboard
  python main.py --create-user      # Create admin/teacher user
  python main.py --init-db          # Initialize database
  python main.py --status           # Show system status
  python main.py --backup           # Create database backup
  python main.py --list-backups     # List available backups
        """
    )
    
    parser.add_argument('--register', action='store_true',
                       help='Launch registration module')
    parser.add_argument('--recognize', action='store_true',
                       help='Launch recognition module')
    parser.add_argument('--dashboard', action='store_true',
                       help='Launch web dashboard')
    parser.add_argument('--create-user', action='store_true',
                       help='Create admin or teacher user')
    parser.add_argument('--init-db', action='store_true',
                       help='Initialize database')
    parser.add_argument('--status', action='store_true',
                       help='Show system status')
    parser.add_argument('--backup', action='store_true',
                       help='Create database backup')
    parser.add_argument('--list-backups', action='store_true',
                       help='List available backups')
    
    args = parser.parse_args()
    
    # Create application instance
    app = FassApplication()
    
    # Handle command-line arguments
    if args.init_db:
        app.initialize_database()
    elif args.create_user:
        app.create_user()
    elif args.status:
        status = app.check_system_initialization()
        app.display_system_status(status)
    elif args.backup:
        app.backup_database()
    elif args.list_backups:
        app.list_backups()
    elif args.register:
        app.launch_registration()
    elif args.recognize:
        app.launch_recognition()
    elif args.dashboard:
        app.launch_dashboard()
    else:
        # No arguments provided, run interactive menu
        app.run_interactive()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nApplication terminated by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n[X] Fatal error: {e}")
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
