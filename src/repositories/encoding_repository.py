"""Encoding repository for face encoding storage and retrieval"""
import pickle
import os
from typing import Dict, List, Optional
from pathlib import Path
import numpy as np
import yaml
import shutil
from datetime import datetime


def load_config() -> dict:
    """Load configuration from config.yaml
    
    Returns:
        Configuration dictionary
    """
    config_path = Path(__file__).parent.parent.parent / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def get_encodings_path(config: Optional[dict] = None) -> str:
    """Get encodings file path from configuration
    
    Args:
        config: Configuration dictionary (loads from file if None)
        
    Returns:
        Absolute path to encodings file
    """
    if config is None:
        config = load_config()
    
    encodings_path = config['encodings']['path']
    # Convert to absolute path relative to project root
    if not os.path.isabs(encodings_path):
        project_root = Path(__file__).parent.parent.parent
        encodings_path = project_root / encodings_path
    
    return str(encodings_path)


class EncodingRepository:
    """Repository for face encoding storage and retrieval using pickle"""
    
    def __init__(self, encodings_path: Optional[str] = None):
        """Initialize repository with encodings file path
        
        Args:
            encodings_path: Path to encodings pickle file (uses config if None)
        """
        self.encodings_path = encodings_path or get_encodings_path()
        
        # Load config only if using default path
        if encodings_path is None:
            self.config = load_config()
        else:
            # Use minimal config for custom paths (e.g., testing)
            self.config = {'encodings': {'backup_enabled': False}}
        
        # Ensure encodings directory exists
        encodings_dir = os.path.dirname(self.encodings_path)
        if encodings_dir and not os.path.exists(encodings_dir):
            os.makedirs(encodings_dir, exist_ok=True)
        
        # Initialize empty encodings file if it doesn't exist or is empty
        if not os.path.exists(self.encodings_path) or os.path.getsize(self.encodings_path) == 0:
            self._save_encodings({})
    
    def _load_encodings(self) -> Dict[str, List[np.ndarray]]:
        """Load all encodings from pickle file
        
        Returns:
            Dictionary mapping NIS to list of face encodings
            
        Raises:
            IOError: If file cannot be read
            pickle.UnpicklingError: If file is corrupted
        """
        try:
            with open(self.encodings_path, 'rb') as f:
                encodings = pickle.load(f)
                
            # Validate structure
            if not isinstance(encodings, dict):
                raise ValueError("Encodings file has invalid structure")
            
            return encodings
            
        except FileNotFoundError:
            # Return empty dict if file doesn't exist
            return {}
        
        except (pickle.UnpicklingError, EOFError) as e:
            raise IOError(f"Corrupted encodings file: {e}")
    
    def _save_encodings(self, encodings: Dict[str, List[np.ndarray]]) -> None:
        """Save all encodings to pickle file
        
        Args:
            encodings: Dictionary mapping NIS to list of face encodings
            
        Raises:
            IOError: If file cannot be written
        """
        try:
            # Create backup if enabled
            if self.config['encodings'].get('backup_enabled', False):
                self._create_backup()
            
            # Write to temporary file first for atomic operation
            temp_path = self.encodings_path + '.tmp'
            
            with open(temp_path, 'wb') as f:
                pickle.dump(encodings, f, protocol=pickle.HIGHEST_PROTOCOL)
            
            # Atomic rename
            if os.path.exists(self.encodings_path):
                os.replace(temp_path, self.encodings_path)
            else:
                os.rename(temp_path, self.encodings_path)
                
        except Exception as e:
            # Clean up temp file if it exists
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise IOError(f"Failed to save encodings: {e}")
    
    def _create_backup(self) -> None:
        """Create backup of encodings file"""
        if not os.path.exists(self.encodings_path):
            return
        
        try:
            # Get backup directory from encodings path
            encodings_dir = os.path.dirname(self.encodings_path)
            backup_dir = os.path.join(encodings_dir, 'backups')
            os.makedirs(backup_dir, exist_ok=True)
            
            # Create backup with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"encodings_backup_{timestamp}.pkl"
            backup_path = os.path.join(backup_dir, backup_filename)
            
            shutil.copy2(self.encodings_path, backup_path)
            
        except Exception as e:
            print(f"Warning: Failed to create backup: {e}")
    
    def save(self, nis: str, encodings: List[np.ndarray]) -> bool:
        """Save face encodings for a student
        
        Args:
            nis: Student identification number
            encodings: List of face encoding arrays
            
        Returns:
            True if successful, False otherwise
            
        Raises:
            ValueError: If encodings list is empty or invalid
            IOError: If file operation fails
        """
        if not encodings:
            raise ValueError("Encodings list cannot be empty")
        
        # Validate encodings are numpy arrays and contain valid values
        for i, encoding in enumerate(encodings):
            if not isinstance(encoding, np.ndarray):
                raise ValueError(f"Encoding {i} is not a numpy array")
            
            # Check for NaN or Inf
            if np.any(np.isnan(encoding)):
                raise ValueError(f"Encoding {i} contains NaN values")
            
            if np.any(np.isinf(encoding)):
                raise ValueError(f"Encoding {i} contains Inf values")
            
            # Check shape
            if encoding.size == 0:
                raise ValueError(f"Encoding {i} is empty")
        
        try:
            all_encodings = self._load_encodings()
            all_encodings[nis] = encodings
            self._save_encodings(all_encodings)
            return True
            
        except Exception as e:
            print(f"Error saving encodings for {nis}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def save_encodings(self, encodings_dict: Dict[str, List[np.ndarray]]) -> bool:
        """Save multiple face encodings at once
        
        Args:
            encodings_dict: Dictionary mapping NIS to list of face encodings
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self._save_encodings(encodings_dict)
            return True
        except Exception as e:
            print(f"Error saving encodings: {e}")
            return False
    
    def get(self, nis: str) -> Optional[List[np.ndarray]]:
        """Retrieve face encodings for a student
        
        Args:
            nis: Student identification number
            
        Returns:
            List of face encoding arrays if found, None otherwise
        """
        try:
            all_encodings = self._load_encodings()
            return all_encodings.get(nis)
            
        except Exception as e:
            print(f"Error retrieving encodings for {nis}: {e}")
            return None
    
    def get_all(self) -> Dict[str, List[np.ndarray]]:
        """Retrieve all face encodings
        
        Returns:
            Dictionary mapping NIS to list of face encodings
        """
        try:
            return self._load_encodings()
            
        except Exception as e:
            print(f"Error retrieving all encodings: {e}")
            return {}
    
    def delete(self, nis: str) -> bool:
        """Delete face encodings for a student
        
        Args:
            nis: Student identification number
            
        Returns:
            True if successful, False if student not found or error occurs
        """
        try:
            all_encodings = self._load_encodings()
            
            if nis not in all_encodings:
                return False
            
            del all_encodings[nis]
            self._save_encodings(all_encodings)
            return True
            
        except Exception as e:
            print(f"Error deleting encodings for {nis}: {e}")
            return False
    
    def exists(self, nis: str) -> bool:
        """Check if encodings exist for a student
        
        Args:
            nis: Student identification number
            
        Returns:
            True if encodings exist, False otherwise
        """
        try:
            all_encodings = self._load_encodings()
            return nis in all_encodings
            
        except Exception as e:
            print(f"Error checking encodings for {nis}: {e}")
            return False
    
    def update(self, nis: str, encodings: List[np.ndarray]) -> bool:
        """Update face encodings for a student
        
        Args:
            nis: Student identification number
            encodings: New list of face encoding arrays
            
        Returns:
            True if successful, False otherwise
        """
        # Update is same as save for this implementation
        return self.save(nis, encodings)
    
    def count(self) -> int:
        """Get total number of students with encodings
        
        Returns:
            Number of students with stored encodings
        """
        try:
            all_encodings = self._load_encodings()
            return len(all_encodings)
            
        except Exception as e:
            print(f"Error counting encodings: {e}")
            return 0
    
    def verify_integrity(self) -> bool:
        """Verify integrity of encodings file
        
        Returns:
            True if file is valid and readable, False otherwise
        """
        try:
            encodings = self._load_encodings()
            
            # Validate structure
            if not isinstance(encodings, dict):
                return False
            
            # Validate each entry
            for nis, encoding_list in encodings.items():
                if not isinstance(nis, str):
                    return False
                if not isinstance(encoding_list, list):
                    return False
                for encoding in encoding_list:
                    if not isinstance(encoding, np.ndarray):
                        return False
            
            return True
            
        except Exception:
            return False
