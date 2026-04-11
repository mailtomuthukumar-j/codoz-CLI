"""
Job Queue — SQLite-backed async job queue for parallel pipeline execution.

Manages job lifecycle, status tracking, and parallel execution of
dataset generation pipelines using ThreadPoolExecutor.
"""

import sqlite3
import json
import os
import sys
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import traceback

try:
    from .user_config import USER_DB_PATH
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from core.user_config import USER_DB_PATH


class JobQueue:
    """
    SQLite-backed job queue for managing dataset generation jobs.
    
    Supports parallel execution of multiple domain pipelines concurrently.
    """

    def __init__(self, db_path: str = None):
        """
        Initialize the job queue.
        
        Args:
            db_path: Path to the SQLite database file (defaults to user-specific path)
        """
        if db_path is None:
            db_path = USER_DB_PATH
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = None
        self._lock = threading.Lock()
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection, creating if needed."""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _init_db(self) -> None:
        """Initialize database schema."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id      TEXT PRIMARY KEY,
                domain      TEXT NOT NULL,
                config      TEXT NOT NULL,
                status      TEXT DEFAULT 'pending',
                progress    INTEGER DEFAULT 0,
                agent_state TEXT DEFAULT '{}',
                result_path TEXT,
                quality_score REAL,
                error_msg   TEXT,
                created_at  TEXT,
                updated_at  TEXT
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)
        """)
        
        conn.commit()

    def create_job(self, job_id: str, domain: str, config: dict) -> str:
        """
        Create a new job entry.
        
        Args:
            job_id: Unique job identifier
            domain: Domain this job processes
            config: Full job configuration dictionary
            
        Returns:
            The job_id
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        now = datetime.utcnow().isoformat()
        cursor.execute("""
            INSERT INTO jobs (job_id, domain, config, status, created_at, updated_at)
            VALUES (?, ?, ?, 'pending', ?, ?)
        """, (job_id, domain, json.dumps(config), now, now))
        
        conn.commit()
        return job_id

    def update_job(self, job_id: str, **kwargs) -> None:
        """
        Update job fields.
        
        Args:
            job_id: Job to update
            **kwargs: Fields to update (status, progress, agent_state, etc.)
        """
        if not kwargs:
            return
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        allowed_fields = {
            'status', 'progress', 'agent_state', 'result_path',
            'quality_score', 'error_msg'
        }
        
        updates = []
        values = []
        for key, value in kwargs.items():
            if key in allowed_fields:
                updates.append(f"{key} = ?")
                if key == 'agent_state' and isinstance(value, dict):
                    values.append(json.dumps(value))
                else:
                    values.append(value)
        
        if updates:
            values.append(datetime.utcnow().isoformat())
            values.append(job_id)
            
            cursor.execute(f"""
                UPDATE jobs SET {', '.join(updates)}, updated_at = ?
                WHERE job_id = ?
            """, values)
            
            conn.commit()

    def get_job(self, job_id: str) -> Optional[dict]:
        """
        Get a job by ID.
        
        Args:
            job_id: Job to retrieve
            
        Returns:
            Job dictionary or None if not found
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
        row = cursor.fetchone()
        
        if row is None:
            return None
        
        result = dict(row)
        result['config'] = json.loads(result['config'])
        result['agent_state'] = json.loads(result['agent_state'])
        return result

    def list_jobs(self) -> list[dict]:
        """
        List all jobs.
        
        Returns:
            List of job dictionaries ordered by created_at descending
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs ORDER BY created_at DESC")
        rows = cursor.fetchall()
        
        result = []
        for row in rows:
            job = dict(row)
            job['config'] = json.loads(job['config'])
            job['agent_state'] = json.loads(job['agent_state'])
            result.append(job)
        
        return result

    def get_jobs_by_status(self, status: str) -> list[dict]:
        """
        Get jobs by status.
        
        Args:
            status: Status to filter by (pending, running, done, failed)
            
        Returns:
            List of matching job dictionaries
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC", (status,))
        rows = cursor.fetchall()
        
        result = []
        for row in rows:
            job = dict(row)
            job['config'] = json.loads(job['config'])
            job['agent_state'] = json.loads(job['agent_state'])
            result.append(job)
        
        return result

    def run_parallel_jobs(
        self,
        job_configs: list[dict],
        max_workers: int = 3,
        executor_fn: callable = None
    ) -> dict[str, Any]:
        """
        Run multiple jobs in parallel using ThreadPoolExecutor.
        
        Args:
            job_configs: List of dicts with 'job_id', 'domain', 'config'
            max_workers: Maximum concurrent threads
            executor_fn: Function to execute for each job
            
        Returns:
            Dict mapping job_id to result or exception
        """
        results = {}
        
        def run_single(config):
            job_id = config['job_id']
            try:
                self.update_job(job_id, status='running')
                if executor_fn:
                    result = executor_fn(config)
                    results[job_id] = result
                    self.update_job(job_id, status='done')
                return job_id, None
            except Exception as e:
                error_msg = f"{type(e).__name__}: {str(e)}"
                results[job_id] = {'error': error_msg, 'traceback': traceback.format_exc()}
                self.update_job(job_id, status='failed', error_msg=error_msg)
                return job_id, error_msg
        
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(run_single, cfg): cfg for cfg in job_configs}
            
            for future in as_completed(futures):
                cfg = futures[future]
                try:
                    job_id, error = future.result()
                    if error:
                        print(f"[JobQueue] Job {job_id} failed: {error}")
                except Exception as e:
                    print(f"[JobQueue] Future error: {e}")
        
        return results

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def search_jobs(self, partial_id: str) -> Optional[dict]:
        """
        Search for a job by partial ID (prefix match).
        
        Args:
            partial_id: Partial job ID to search for
            
        Returns:
            First matching job or None
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT * FROM jobs WHERE job_id LIKE ? ORDER BY created_at DESC LIMIT 1",
            (f"{partial_id}%",)
        )
        row = cursor.fetchone()
        
        if row is None:
            return None
        
        result = dict(row)
        result['config'] = json.loads(result['config'])
        result['agent_state'] = json.loads(result['agent_state'])
        return result


def main():
    """CLI entry point for job queue status command."""
    if len(sys.argv) > 1 and sys.argv[1] == 'status':
        if len(sys.argv) < 3:
            print("Usage: python job_queue.py status <job_id>")
            sys.exit(1)
        
        job_id = sys.argv[2]
        queue = JobQueue()
        job = queue.search_jobs(job_id)
        
        if job is None:
            job = queue.get_job(job_id)
        
        if job is None:
            print(json.dumps({"error": f"Job {job_id} not found"}))
        else:
            print(json.dumps(job, indent=2))
    else:
        print("Usage: python job_queue.py status <job_id>")
        sys.exit(1)


if __name__ == "__main__":
    main()
