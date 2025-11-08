"""
Job model for QueueCTL.

This module defines the Job class which represents a job in the queue system.
"""
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, Dict, Optional


class JobState(Enum):
    """Possible states of a job."""
    PENDING = auto()
    RUNNING = auto()
    COMPLETED = auto()
    FAILED = auto()
    RETRYING = auto()


@dataclass
class Job:
    """Represents a job in the queue system.
    
    Attributes:
        command: The command to execute
        args: List of command arguments
        kwargs: Dictionary of keyword arguments
        job_id: Unique identifier for the job
        state: Current state of the job
        attempts: Number of attempts made to run the job
        max_retries: Maximum number of retry attempts
        created_at: When the job was created (UNIX timestamp)
        updated_at: When the job was last updated (UNIX timestamp)
        result: Result of the job execution if successful
        error: Error message if the job failed
        metadata: Additional metadata about the job
    """
    command: str
    args: list = field(default_factory=list)
    kwargs: dict = field(default_factory=dict)
    job_id: str = field(default_factory=lambda: f"job_{int(time.time() * 1000)}")
    state: JobState = JobState.PENDING
    attempts: int = 0
    max_retries: int = 3
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    result: Optional[Any] = None
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert the job to a dictionary.
        
        Returns:
            Dictionary representation of the job
        """
        data = asdict(self)
        data["state"] = self.state.name
        data["created_at"] = datetime.fromtimestamp(self.created_at).isoformat()
        data["updated_at"] = datetime.fromtimestamp(self.updated_at).isoformat()
        return data

    def to_json(self) -> str:
        """Convert the job to a JSON string.
        
        Returns:
            JSON string representation of the job
        """
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Job':
        """Create a Job instance from a dictionary.
        
        Args:
            data: Dictionary containing job data
            
        Returns:
            Job instance
        """
        data = data.copy()
        data["state"] = JobState[data["state"]]
        
        # Convert string timestamps back to floats
        if isinstance(data.get("created_at"), str):
            data["created_at"] = datetime.fromisoformat(data["created_at"]).timestamp()
        if isinstance(data.get("updated_at"), str):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"]).timestamp()
            
        return cls(**data)

    @classmethod
    def from_json(cls, json_str: str) -> 'Job':
        """Create a Job instance from a JSON string.
        
        Args:
            json_str: JSON string containing job data
            
        Returns:
            Job instance
        """
        return cls.from_dict(json.loads(json_str))
    
    def update_state(self, new_state: JobState) -> None:
        """Update the job state and set the updated_at timestamp.
        
        Args:
            new_state: New state for the job
        """
        self.state = new_state
        self.updated_at = time.time()
        
        if new_state in (JobState.RUNNING, JobState.RETRYING):
            self.attempts += 1
    
    def __str__(self) -> str:
        """Return a string representation of the job."""
        return (
            f"Job(id={self.job_id}, command={self.command}, "
            f"state={self.state.name}, attempts={self.attempts}/"
            f"{self.max_retries})"
        )
