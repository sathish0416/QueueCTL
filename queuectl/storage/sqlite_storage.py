"""SQLite storage implementation for QueueCTL."""
import json
import sqlite3
import time
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

from queuectl.models import Job, JobState
from queuectl.storage.base import BaseStorage, JobNotFoundError, StorageError
from queuectl.config import config


class SQLiteStorage(BaseStorage):
    """SQLite-based storage implementation for QueueCTL."""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize the SQLite storage.
        
        Args:
            db_path: Path to the SQLite database file. If None, uses the path from config.
        """
        self.db_path = db_path or str(Path(config.get("storage_path")) / "queuectl.db")
        self._conn = None
        self._ensure_db_path()
        # Don't create connection or schema until first use
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection, creating it if necessary."""
        if self._conn is None:
            try:
                self._conn = sqlite3.connect(
                    self.db_path,
                    timeout=30.0,
                    isolation_level="IMMEDIATE",  # Better for concurrent access
                    detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
                )
                self._conn.row_factory = sqlite3.Row
                # Enable WAL mode for better concurrency
                self._conn.execute("PRAGMA journal_mode=WAL")
                # Enable foreign key constraints
                self._conn.execute("PRAGMA foreign_keys=ON")
                # Ensure schema exists
                self._ensure_schema()
            except sqlite3.Error as e:
                if self._conn:
                    self._conn.close()
                    self._conn = None
                raise StorageError(f"Failed to connect to database: {str(e)}") from e
        return self._conn
    
    def _ensure_db_path(self) -> None:
        """Ensure the database directory exists."""
        db_path = Path(self.db_path)
        if not db_path.parent.exists():
            db_path.parent.mkdir(parents=True, exist_ok=True)
    
    def _ensure_schema(self) -> None:
        """Ensure the database schema exists."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Jobs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    command TEXT NOT NULL,
                    args TEXT NOT NULL,
                    kwargs TEXT NOT NULL,
                    state TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_retries INTEGER NOT NULL DEFAULT 3,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    result TEXT,
                    error TEXT,
                    metadata TEXT NOT NULL
                )
            ''')
            
            # Indexes for faster lookups
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_jobs_state 
                ON jobs(state)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_jobs_created_at 
                ON jobs(created_at)
            ''')
            
            # Job dependencies table (for future use)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS job_dependencies (
                    job_id TEXT NOT NULL,
                    depends_on_id TEXT NOT NULL,
                    PRIMARY KEY (job_id, depends_on_id),
                    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
                    FOREIGN KEY (depends_on_id) REFERENCES jobs(id) ON DELETE CASCADE
                )
            ''')
            
            conn.commit()
    
    def _job_from_row(self, row: sqlite3.Row) -> Job:
        """Convert a database row to a Job object."""
        job_data = dict(row)
        
        # Map 'id' to 'job_id' which is what the Job class expects
        if 'id' in job_data:
            job_data['job_id'] = job_data.pop('id')
        
        # Deserialize JSON fields
        for field in ['args', 'kwargs', 'metadata']:
            if job_data.get(field):
                job_data[field] = json.loads(job_data[field])
        
        # Handle result field
        if job_data.get('result'):
            job_data['result'] = json.loads(job_data['result'])
        
        # Convert state string to enum
        if 'state' in job_data:
            job_data['state'] = JobState[job_data['state']]
        
        # Only pass the fields that Job.__init__ expects
        valid_fields = {
            'job_id', 'command', 'args', 'kwargs', 'state', 'attempts',
            'max_retries', 'created_at', 'updated_at', 'result', 'error', 'metadata'
        }
        filtered_data = {k: v for k, v in job_data.items() if k in valid_fields}
        
        return Job(**filtered_data)
    
    def _job_to_row(self, job: Job) -> Tuple:
        """Convert a Job object to a database row tuple."""
        return (
            job.job_id,
            job.command,
            json.dumps(job.args),
            json.dumps(job.kwargs),
            job.state.name,
            job.attempts,
            job.max_retries,
            job.created_at,
            job.updated_at,
            json.dumps(job.result) if job.result is not None else None,
            job.error,
            json.dumps(job.metadata)
        )
    
    def add_job(self, job: Job) -> str:
        """Add a new job to storage."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO jobs (
                        id, command, args, kwargs, state, attempts, max_retries,
                        created_at, updated_at, result, error, metadata
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', self._job_to_row(job))
                conn.commit()
                return job.job_id
        except sqlite3.Error as e:
            raise StorageError(f"Failed to add job: {str(e)}") from e
    
    def get_job(self, job_id: str) -> Optional[Job]:
        """Retrieve a job by its ID."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM jobs WHERE id = ?', (job_id,))
                row = cursor.fetchone()
                if not row:
                    return None
                return self._job_from_row(row)
        except sqlite3.Error as e:
            raise StorageError(f"Failed to get job {job_id}: {str(e)}") from e
    
    def update_job(self, job: Job) -> None:
        """Update an existing job."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE jobs
                    SET command = ?,
                        args = ?,
                        kwargs = ?,
                        state = ?,
                        attempts = ?,
                        max_retries = ?,
                        updated_at = ?,
                        result = ?,
                        error = ?,
                        metadata = ?
                    WHERE id = ?
                ''', (
                    job.command,
                    json.dumps(job.args),
                    json.dumps(job.kwargs),
                    job.state.name,
                    job.attempts,
                    job.max_retries,
                    job.updated_at,
                    json.dumps(job.result) if job.result is not None else None,
                    job.error,
                    json.dumps(job.metadata),
                    job.job_id
                ))
                if cursor.rowcount == 0:
                    raise JobNotFoundError(f"Job {job.job_id} not found")
                conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to update job {job.job_id}: {str(e)}") from e
    
    def delete_job(self, job_id: str) -> None:
        """Delete a job from storage."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM jobs WHERE id = ?', (job_id,))
                if cursor.rowcount == 0:
                    raise JobNotFoundError(f"Job {job_id} not found")
                conn.commit()
        except sqlite3.Error as e:
            raise StorageError(f"Failed to delete job {job_id}: {str(e)}") from e
    
    def list_jobs(
        self,
        state: Optional[JobState] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Job]:
        """List jobs with optional filtering and pagination."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                query = 'SELECT * FROM jobs'
                params = []
                
                if state is not None:
                    query += ' WHERE state = ?'
                    params.append(state.name)
                
                query += ' ORDER BY created_at DESC LIMIT ? OFFSET ?'
                params.extend([limit, offset])
                
                cursor.execute(query, params)
                return [self._job_from_row(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to list jobs: {str(e)}") from e
    
    def count_jobs(self, state: Optional[JobState] = None) -> int:
        """Count jobs, optionally filtered by state."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                if state is not None:
                    cursor.execute('SELECT COUNT(*) FROM jobs WHERE state = ?', (state.name,))
                else:
                    cursor.execute('SELECT COUNT(*) FROM jobs')
                
                return cursor.fetchone()[0]
        except sqlite3.Error as e:
            raise StorageError(f"Failed to count jobs: {str(e)}") from e
    
    def get_next_pending_job(self) -> Optional[Job]:
        """Get the next pending job to process."""
        try:
            with self._get_connection() as conn:
                # Use a transaction with FOR UPDATE to lock the row
                cursor = conn.cursor()
                
                # Find the oldest pending job that's not locked by another process
                cursor.execute('''
                    SELECT * FROM jobs 
                    WHERE state = ?
                    ORDER BY created_at ASC
                    LIMIT 1
                ''', (JobState.PENDING.name,))
                
                row = cursor.fetchone()
                if not row:
                    return None
                
                # Immediately update the job state to RUNNING
                job = self._job_from_row(row)
                job.update_state(JobState.RUNNING)
                
                cursor.execute('''
                    UPDATE jobs
                    SET state = ?, attempts = attempts + 1, updated_at = ?
                    WHERE id = ? AND state = ?
                ''', (JobState.RUNNING.name, job.updated_at, job.job_id, JobState.PENDING.name))
                
                if cursor.rowcount == 0:
                    # Another process got the job first
                    return None
                
                conn.commit()
                return job
                
        except sqlite3.Error as e:
            if conn:
                conn.rollback()
            raise StorageError(f"Failed to get next pending job: {str(e)}") from e
    
    def close(self) -> None:
        """Close the database connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
