"""Base storage interface for QueueCTL."""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from queuectl.models import Job, JobState


class StorageError(Exception):
    """Base exception for storage-related errors."""
    pass


class JobNotFoundError(StorageError):
    """Raised when a job is not found in storage."""
    pass


class BaseStorage(ABC):
    """Abstract base class for job storage backends."""
    
    @abstractmethod
    def add_job(self, job: Job) -> str:
        """Add a new job to storage.
        
        Args:
            job: The job to add
            
        Returns:
            The ID of the added job
        """
        pass
    
    @abstractmethod
    def get_job(self, job_id: str) -> Optional[Job]:
        """Retrieve a job by its ID.
        
        Args:
            job_id: The ID of the job to retrieve
            
        Returns:
            The job if found, None otherwise
        """
        pass
    
    @abstractmethod
    def update_job(self, job: Job) -> None:
        """Update an existing job.
        
        Args:
            job: The job with updated information
            
        Raises:
            JobNotFoundError: If the job doesn't exist
        """
        pass
    
    @abstractmethod
    def delete_job(self, job_id: str) -> None:
        """Delete a job from storage.
        
        Args:
            job_id: The ID of the job to delete
            
        Raises:
            JobNotFoundError: If the job doesn't exist
        """
        pass
    
    @abstractmethod
    def list_jobs(
        self,
        state: Optional[JobState] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Job]:
        """List jobs with optional filtering and pagination.
        
        Args:
            state: Filter by job state
            limit: Maximum number of jobs to return
            offset: Number of jobs to skip
            
        Returns:
            List of matching jobs
        """
        pass
    
    @abstractmethod
    def count_jobs(self, state: Optional[JobState] = None) -> int:
        """Count jobs, optionally filtered by state.
        
        Args:
            state: Filter by job state
            
        Returns:
            Number of matching jobs
        """
        pass
    
    @abstractmethod
    def get_next_pending_job(self) -> Optional[Job]:
        """Get the next pending job to process.
        
        Returns:
            The next pending job, or None if none are available
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close the storage connection and release resources."""
        pass
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
