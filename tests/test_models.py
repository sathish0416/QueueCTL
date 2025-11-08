"""Tests for the Job model."""
import json
import time
import unittest
from datetime import datetime
from unittest.mock import patch

from queuectl.models import Job, JobState


class TestJobModel(unittest.TestCase):
    """Test cases for the Job model."""
    
    def setUp(self):
        """Set up test data."""
        self.test_command = "test_command"
        self.test_args = ["arg1", 2, True]
        self.test_kwargs = {"key1": "value1", "key2": 123}
        self.test_metadata = {"priority": 1, "source": "test"}
        
    def test_create_job_with_defaults(self):
        """Test creating a job with default values."""
        job = Job(command=self.test_command)
        
        self.assertEqual(job.command, self.test_command)
        self.assertEqual(job.args, [])
        self.assertEqual(job.kwargs, {})
        self.assertEqual(job.state, JobState.PENDING)
        self.assertEqual(job.attempts, 0)
        self.assertEqual(job.max_retries, 3)
        self.assertIsNone(job.result)
        self.assertIsNone(job.error)
        self.assertEqual(job.metadata, {})
        self.assertIsNotNone(job.job_id)
        self.assertIsNotNone(job.created_at)
        self.assertIsNotNone(job.updated_at)
    
    def test_create_job_with_custom_values(self):
        """Test creating a job with custom values."""
        job = Job(
            command=self.test_command,
            args=self.test_args,
            kwargs=self.test_kwargs,
            job_id="custom_id",
            state=JobState.PENDING,
            attempts=2,
            max_retries=5,
            result={"output": "test"},
            error=None,
            metadata=self.test_metadata
        )
        
        self.assertEqual(job.command, self.test_command)
        self.assertEqual(job.args, self.test_args)
        self.assertEqual(job.kwargs, self.test_kwargs)
        self.assertEqual(job.job_id, "custom_id")
        self.assertEqual(job.state, JobState.PENDING)
        self.assertEqual(job.attempts, 2)
        self.assertEqual(job.max_retries, 5)
        self.assertEqual(job.result, {"output": "test"})
        self.assertIsNone(job.error)
        self.assertEqual(job.metadata, self.test_metadata)
    
    def test_update_state(self):
        """Test updating job state and timestamps."""
        job = Job(command=self.test_command)
        initial_updated = job.updated_at
        
        # Small delay to ensure timestamps are different
        time.sleep(0.01)
        
        job.update_state(JobState.RUNNING)
        
        self.assertEqual(job.state, JobState.RUNNING)
        self.assertEqual(job.attempts, 1)
        self.assertGreater(job.updated_at, initial_updated)
        
        # Test state transition that doesn't increment attempts
        initial_updated = job.updated_at
        time.sleep(0.01)
        job.update_state(JobState.COMPLETED)
        
        self.assertEqual(job.state, JobState.COMPLETED)
        self.assertEqual(job.attempts, 1)  # Should not increment for COMPLETED
        self.assertGreater(job.updated_at, initial_updated)
    
    def test_to_dict(self):
        """Test converting job to dictionary."""
        job = Job(
            command=self.test_command,
            args=self.test_args,
            kwargs=self.test_kwargs,
            job_id="test_id",
            metadata=self.test_metadata
        )
        
        job_dict = job.to_dict()
        
        self.assertEqual(job_dict["command"], self.test_command)
        self.assertEqual(job_dict["args"], self.test_args)
        self.assertEqual(job_dict["kwargs"], self.test_kwargs)
        self.assertEqual(job_dict["job_id"], "test_id")
        self.assertEqual(job_dict["state"], "PENDING")
        self.assertEqual(job_dict["attempts"], 0)
        self.assertEqual(job_dict["max_retries"], 3)
        self.assertEqual(job_dict["metadata"], self.test_metadata)
        self.assertIn("created_at", job_dict)
        self.assertIn("updated_at", job_dict)
        
        # Check that timestamps are ISO formatted strings
        self.assertIsInstance(job_dict["created_at"], str)
        self.assertIsInstance(job_dict["updated_at"], str)
        datetime.fromisoformat(job_dict["created_at"])  # Should not raise
        datetime.fromisoformat(job_dict["updated_at"])  # Should not raise
    
    def test_to_from_json_roundtrip(self):
        """Test JSON serialization and deserialization."""
        job = Job(
            command=self.test_command,
            args=self.test_args,
            kwargs=self.test_kwargs,
            job_id="test_id",
            metadata=self.test_metadata
        )
        
        # Update state to ensure state transitions work
        job.update_state(JobState.RUNNING)
        
        # Convert to JSON and back
        json_str = job.to_json()
        new_job = Job.from_json(json_str)
        
        # Check that all attributes are preserved
        self.assertEqual(new_job.command, job.command)
        self.assertEqual(new_job.args, job.args)
        self.assertEqual(new_job.kwargs, job.kwargs)
        self.assertEqual(new_job.job_id, job.job_id)
        self.assertEqual(new_job.state, job.state)
        self.assertEqual(new_job.attempts, job.attempts)
        self.assertEqual(new_job.max_retries, job.max_retries)
        self.assertEqual(new_job.result, job.result)
        self.assertEqual(new_job.error, job.error)
        self.assertEqual(new_job.metadata, job.metadata)
        # Use assertAlmostEqual for floating point timestamps to handle precision differences
        self.assertAlmostEqual(new_job.created_at, job.created_at, places=6)
        self.assertAlmostEqual(new_job.updated_at, job.updated_at, places=6)
    
    def test_str_representation(self):
        """Test string representation of the job."""
        job = Job(command=self.test_command, job_id="test_id")
        job_str = str(job)
        
        self.assertIn("test_id", job_str)
        self.assertIn(self.test_command, job_str)
        self.assertIn("PENDING", job_str)
        self.assertIn("0/3", job_str)  # attempts/max_retries
        
        # Update state and check string representation updates
        job.update_state(JobState.RUNNING)
        job_str = str(job)
        self.assertIn("RUNNING", job_str)
        self.assertIn("1/3", job_str)


if __name__ == "__main__":
    unittest.main()
