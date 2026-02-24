"""Configuration loader for FASS"""

import yaml
from pathlib import Path
from typing import Any, Dict


class Config:
    """Configuration manager for FASS"""
    
    _instance = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self) -> None:
        """Load configuration from config.yaml"""
        config_path = Path(__file__).parent.parent.parent / "config.yaml"
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, 'r') as f:
            self._config = yaml.safe_load(f)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by dot-notation key (e.g., 'camera.device_id')"""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        
        return value
    
    def get_section(self, section: str) -> Dict[str, Any]:
        """Get entire configuration section"""
        return self._config.get(section, {})
    
    @property
    def camera(self) -> Dict[str, Any]:
        """Get camera configuration"""
        return self.get_section('camera')
    
    @property
    def recognition(self) -> Dict[str, Any]:
        """Get recognition configuration"""
        return self.get_section('recognition')
    
    @property
    def quality(self) -> Dict[str, Any]:
        """Get quality configuration"""
        return self.get_section('quality')


# Singleton instance
config = Config()


def load_config() -> Dict[str, Any]:
    """Load configuration from config.yaml
    
    Returns:
        Configuration dictionary
    """
    return config._config
