"""Tests for SQLite storage implementation."""
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from queuectl.models import Job, JobState
from queuectl.storage import SQLiteStorage, JobNotFoundError, StorageError


class TestSQLiteStorage(unittest.TestCase):
    """Test cases for SQLiteStorage."""
    
    def setUp(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_queuectl.db')
        self.storage = SQLiteStorage(db_path=self.db_path)
        
        # Test job data
        self.test_job = Job(
            command="test_command",
            args=["arg1", 2, True],
            kwargs={"key1": "value1"},
            job_id="test_job_1",
            max_retries=3,
            metadata={"priority": 1}
        )
    
    def tearDown(self):
        """Clean up after tests."""
        self.storage.close()
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
        os.rmdir(self.temp_dir)
    
    def test_add_and_get_job(self):
        """Test adding and retrieving a job."""
        # Add job
        job_id = self.storage.add_job(self.test_job)
        self.assertEqual(job_id, self.test_job.job_id)
        
        # Retrieve job
        retrieved_job = self.storage.get_job(job_id)
        self.assertIsNotNone(retrieved_job)
        self.assertEqual(retrieved_job.job_id, self.test_job.job_id)
        self.assertEqual(retrieved_job.command, self.test_job.command)
        self.assertEqual(retrieved_job.args, self.test_job.args)
        self.assertEqual(retrieved_job.kwargs, self.test_job.kwargs)
        self.assertEqual(retrieved_job.state, JobState.PENDING)
    
    def test_get_nonexistent_job(self):
        """Test retrieving a non-existent job returns None."""
        job = self.storage.get_job("nonexistent_id")
        self.assertIsNone(job)
    
    def test_update_job(self):
        """Test updating a job."""
        # Add job
        job_id = self.storage.add_job(self.test_job)
        
        # Update job
        updated_job = Job(
            job_id=job_id,
            command="updated_command",
            args=[],
            kwargs={},
            state=JobState.COMPLETED,
            result={"output": "success"},
            attempts=1,
            max_retries=3,
            created_at=time.time(),
            updated_at=time.time(),
            metadata={"priority": 2}
        )
        
        self.storage.update_job(updated_job)
        
        # Verify update
        retrieved_job = self.storage.get_job(job_id)
        self.assertEqual(retrieved_job.command, "updated_command")
        self.assertEqual(retrieved_job.state, JobState.COMPLETED)
        self.assertEqual(retrieved_job.result, {"output": "success"})
        self.assertEqual(retrieved_job.metadata["priority"], 2)
    
    def test_update_nonexistent_job(self):
        """Test updating a non-existent job raises JobNotFoundError."""
        job = Job(command="test", job_id="nonexistent")
        with self.assertRaises(JobNotFoundError):
            self.storage.update_job(job)
    
    def test_delete_job(self):
        """Test deleting a job."""
        # Add job
        job_id = self.storage.add_job(self.test_job)
        
        # Delete job
        self.storage.delete_job(job_id)
        
        # Verify deletion
        job = self.storage.get_job(job_id)
        self.assertIsNone(job)
    
    def test_delete_nonexistent_job(self):
        """Test deleting a non-existent job raises JobNotFoundError."""
        with self.assertRaises(JobNotFoundError):
            self.storage.delete_job("nonexistent_id")
    
    def test_list_jobs(self):
        """Test listing jobs with filtering and pagination."""
        # Add test jobs
        jobs = [
            Job(command=f"command_{i}", job_id=f"job_{i}", state=JobState.PENDING)
            for i in range(5)
        ]
        for job in jobs:
            self.storage.add_job(job)
        
        # Add a completed job
        completed_job = Job(
            command="completed_command",
            job_id="completed_job",
            state=JobState.COMPLETED
        )
        self.storage.add_job(completed_job)
        
        # Test listing all jobs
        all_jobs = self.storage.list_jobs()
        self.assertEqual(len(all_jobs), 6)  # 5 pending + 1 completed
        
        # Test filtering by state
        pending_jobs = self.storage.list_jobs(state=JobState.PENDING)
        self.assertEqual(len(pending_jobs), 5)
        
        completed_jobs = self.storage.list_jobs(state=JobState.COMPLETED)
        self.assertEqual(len(completed_jobs), 1)
        self.assertEqual(completed_jobs[0].job_id, "completed_job")
        
        # Test pagination
        first_page = self.storage.list_jobs(limit=2)
        self.assertEqual(len(first_page), 2)
        
        second_page = self.storage.list_jobs(limit=2, offset=2)
        self.assertEqual(len(second_page), 2)
        self.assertNotEqual(first_page[0].job_id, second_page[0].job_id)
    
    def test_count_jobs(self):
        """Test counting jobs with filtering."""
        # Add test jobs
        for i in range(3):
            job = Job(
                command=f"command_{i}",
                job_id=f"job_{i}",
                state=JobState.PENDING
            )
            self.storage.add_job(job)
        
        # Add a completed job
        completed_job = Job(
            command="completed_command",
            job_id="completed_job",
            state=JobState.COMPLETED
        )
        self.storage.add_job(completed_job)
        
        # Test counts
        self.assertEqual(self.storage.count_jobs(), 4)  # Total jobs
        self.assertEqual(self.storage.count_jobs(state=JobState.PENDING), 3)
        self.assertEqual(self.storage.count_jobs(state=JobState.COMPLETED), 1)
        self.assertEqual(self.storage.count_jobs(state=JobState.FAILED), 0)
    
    def test_get_next_pending_job(self):
        """Test getting the next pending job."""
        # Add jobs with different creation times
        jobs = [
            Job(command="oldest", job_id="job1", created_at=time.time() - 10),
            Job(command="middle", job_id="job2", created_at=time.time() - 5),
            Job(command="newest", job_id="job3", created_at=time.time())
        ]
        
        for job in jobs:
            self.storage.add_job(job)
        
        # Should get the oldest job first
        next_job = self.storage.get_next_pending_job()
        self.assertIsNotNone(next_job)
        self.assertEqual(next_job.job_id, "job1")
        self.assertEqual(next_job.state, JobState.RUNNING)
        
        # Next should be the middle job
        next_job = self.storage.get_next_pending_job()
        self.assertEqual(next_job.job_id, "job2")
    
    def test_concurrent_access(self):
        """Test that concurrent access works correctly."""
        # Add a job
        job = Job(command="test", job_id="concurrent_job")
        self.storage.add_job(job)
        
        # Create a second storage instance to simulate another process
        with SQLiteStorage(db_path=self.db_path) as storage2:
            # First process gets the job
            job1 = self.storage.get_next_pending_job()
            self.assertIsNotNone(job1)
            self.assertEqual(job1.job_id, "concurrent_job")
            self.assertEqual(job1.state, JobState.RUNNING)
            
            # Second process should not get the same job
            job2 = storage2.get_next_pending_job()
            self.assertIsNone(job2)
    
    def test_db_connection_handling(self):
        """Test that database connections are properly managed."""
        # Test that connection is created on first use
        self.assertIsNone(self.storage._conn)
        self.storage.get_job("test")  # This should create a connection
        self.assertIsNotNone(self.storage._conn)
        
        # Test that connection is closed properly
        conn = self.storage._conn
        self.storage.close()
        self.assertIsNone(self.storage._conn)
        
        # Test context manager
        with SQLiteStorage(db_path=self.db_path) as storage:
            storage.get_job("test")
            self.assertIsNotNone(storage._conn)
        # Connection should be closed after context
        self.assertIsNone(storage._conn)
    
    def test_error_handling(self):
        """Test error conditions are properly handled."""
        # Test that get_job returns None for non-existent job
        non_existent = self.storage.get_job("non-existent-id")
        self.assertIsNone(non_existent)
        
        # Test connection error handling - this is the most reliable error case to test
        with patch('sqlite3.connect') as mock_connect:
            mock_connect.side_effect = sqlite3.Error("Connection failed")
            with self.assertRaises(StorageError) as cm:
                storage = SQLiteStorage(db_path=":memory:")
                storage.get_job("test")
            self.assertIn("Failed to connect", str(cm.exception))
            
        # Test that we can still use the storage after an error
        job = Job(
            command="test_command",
            job_id="test_job_after_error",
            args=[],
            kwargs={},
            state=JobState.PENDING
        )
        self.storage.add_job(job)
        retrieved = self.storage.get_job("test_job_after_error")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.job_id, "test_job_after_error")


if __name__ == "__main__":
    unittest.main()
