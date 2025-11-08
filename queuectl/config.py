"""Configuration management for QueueCTL."""
import os
from pathlib import Path
from typing import Dict, Any

# Default configuration values
DEFAULT_CONFIG: Dict[str, Any] = {
    # Base directory for storing job data and logs
    "storage_path": str(Path.home() / ".queuectl"),
    
    # Maximum number of times to retry a failed job
    "max_retries": 3,
    
    # Base value for exponential backoff (delay = backoff_base ^ attempts)
    "backoff_base": 2,
    
    # Default number of worker processes
    "worker_count": 1,
    
    # Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    "log_level": "INFO",
    
    # Maximum number of jobs to return in list operations
    "list_limit": 100,
    
    # How long to keep completed jobs (in days) before cleanup
    "retention_days": 7
}

class Config:
    """
    Manages application configuration with support for environment variable overrides.
    """
    
    def __init__(self):
        """Initialize configuration with defaults and environment overrides."""
        # Start with default configuration
        self._config = DEFAULT_CONFIG.copy()
        
        # Apply environment variable overrides
        self._load_from_env()
        
        # Ensure storage directory exists
        os.makedirs(self._config["storage_path"], exist_ok=True)
    
    def _load_from_env(self) -> None:
        """Update configuration from environment variables."""
        # Mapping of environment variables to config keys and their types
        env_mapping = {
            # Format: "ENV_VAR_NAME": ("config_key", type_cast_function)
            "QUEUECTL_STORAGE_PATH": ("storage_path", str),
            "QUEUECTL_MAX_RETRIES": ("max_retries", int),
            "QUEUECTL_BACKOFF_BASE": ("backoff_base", float),
            "QUEUECTL_WORKER_COUNT": ("worker_count", int),
            "QUEUECTL_LOG_LEVEL": ("log_level", str.upper),
            "QUEUECTL_LIST_LIMIT": ("list_limit", int),
            "QUEUECTL_RETENTION_DAYS": ("retention_days", int),
        }
        
        for env_var, (config_key, type_cast) in env_mapping.items():
            if value := os.getenv(env_var):
                try:
                    self._config[config_key] = type_cast(value)
                except (ValueError, TypeError) as e:
                    print(f"Warning: Invalid value for {env_var}: {value}. Using default.")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a configuration value.
        
        Args:
            key: Configuration key to retrieve
            default: Default value to return if key doesn't exist
            
        Returns:
            The configuration value or default if not found
        """
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """
        Set a configuration value.
        
        Args:
            key: Configuration key to set
            value: Value to set
            
        Raises:
            KeyError: If the key is not a valid configuration option
        """
        if key in self._config:
            self._config[key] = value
        else:
            raise KeyError(f"Invalid config key: {key}")
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Get the current configuration as a dictionary.
        
        Returns:
            A copy of the current configuration
        """
        return self._config.copy()

# Create a global configuration instance
config = Config()
