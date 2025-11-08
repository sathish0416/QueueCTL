"""
Tests for the configuration system.
"""
import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path

# Mock dotenv before importing config
import sys
sys.modules['dotenv'] = MagicMock()
sys.modules['dotenv.load_dotenv'] = MagicMock()

from queuectl.config import config, Config

class TestConfig(unittest.TestCase):
    """Test cases for the configuration system."""
    
    def setUp(self):
        """Set up test environment."""
        # Create a temporary directory for testing
        self.temp_dir = tempfile.mkdtemp()
        self.original_config = config.to_dict()
        
    def tearDown(self):
        """Clean up after tests."""
        # Restore original config
        for key, value in self.original_config.items():
            config.set(key, value)
    
    def test_default_values(self):
        """Test that default values are set correctly."""
        self.assertEqual(config.get("max_retries"), 3)
        self.assertEqual(config.get("backoff_base"), 2.0)
        self.assertEqual(config.get("log_level"), "INFO")
    
    def test_environment_overrides(self):
        """Test that environment variables override defaults."""
        with patch.dict(os.environ, {"QUEUECTL_MAX_RETRIES": "5", "QUEUECTL_LOG_LEVEL": "DEBUG"}):
            test_config = Config()
            self.assertEqual(test_config.get("max_retries"), 5)
            self.assertEqual(test_config.get("log_level"), "DEBUG")
    
    def test_invalid_environment_values(self):
        """Test that invalid environment values are ignored."""
        with patch.dict(os.environ, {"QUEUECTL_MAX_RETRIES": "not_an_integer"}):
            test_config = Config()
            # Should use default value when invalid
            self.assertEqual(test_config.get("max_retries"), 3)
    
    def test_set_get(self):
        """Test setting and getting configuration values."""
        config.set("max_retries", 10)
        self.assertEqual(config.get("max_retries"), 10)
    
    def test_invalid_key(self):
        """Test that setting an invalid key raises an error."""
        with self.assertRaises(KeyError):
            config.set("nonexistent_key", "value")
        
        # Getting a non-existent key should return the default
        self.assertIsNone(config.get("nonexistent_key"))
        self.assertEqual(config.get("nonexistent_key", "default"), "default")
    
    def test_storage_directory_creation(self):
        """Test that the storage directory is created if it doesn't exist."""
        temp_path = Path(self.temp_dir) / "test_storage"
        with patch.dict(os.environ, {"QUEUECTL_STORAGE_PATH": str(temp_path)}):
            test_config = Config()
            self.assertTrue(temp_path.exists())
            self.assertTrue(temp_path.is_dir())

if __name__ == "__main__":
    unittest.main()
