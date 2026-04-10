"""
Agent Memory — SQLite-backed persistent memory store.

Provides agents with persistent storage across runs. Agents can
remember facts, store discovered sources, and track source quality
scores over time.
"""

import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Any

from .user_config import USER_DB_PATH


class AgentMemory:
    """
    Persistent memory store using SQLite.
    
    Provides two storage tables:
    - memory: General key-value storage with optional TTL
    - discovered_sources: URL source tracking with quality scores
    """

    def __init__(self, db_path: str = None):
        """
        Initialize the memory store.
        
        Args:
            db_path: Path to the SQLite database file (defaults to user-specific path)
        """
        if db_path is None:
            db_path = USER_DB_PATH
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = None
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
            CREATE TABLE IF NOT EXISTS memory (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                agent TEXT,
                domain TEXT,
                expires_at TEXT,
                created_at TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS discovered_sources (
                url TEXT PRIMARY KEY,
                domain TEXT NOT NULL,
                quality REAL DEFAULT 0.5,
                last_used TEXT,
                success_count INTEGER DEFAULT 0,
                fail_count INTEGER DEFAULT 0
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_domain ON memory(domain)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_sources_domain ON discovered_sources(domain)
        """)
        
        conn.commit()

    def remember(
        self,
        key: str,
        value: Any,
        agent: Optional[str] = None,
        domain: Optional[str] = None,
        ttl_hours: Optional[int] = None
    ) -> None:
        """
        Store a value in memory.
        
        Args:
            key: Unique key for this memory entry
            value: Value to store (will be JSON serialized)
            agent: Optional agent name that created this memory
            domain: Optional domain this memory relates to
            ttl_hours: Optional TTL in hours (None = never expires)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        expires_at = None
        if ttl_hours is not None:
            expires_at = (datetime.utcnow() + timedelta(hours=ttl_hours)).isoformat()
        
        cursor.execute("""
            INSERT OR REPLACE INTO memory (key, value, agent, domain, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (key, json.dumps(value), agent, domain, expires_at, datetime.utcnow().isoformat()))
        
        conn.commit()

    def recall(self, key: str) -> Optional[Any]:
        """
        Retrieve a value from memory.
        
        Args:
            key: Key to look up
            
        Returns:
            The stored value, or None if not found or expired
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT value, expires_at FROM memory WHERE key = ?
        """, (key,))
        
        row = cursor.fetchone()
        if row is None:
            return None
        
        expires_at = row["expires_at"]
        if expires_at:
            if datetime.fromisoformat(expires_at) < datetime.utcnow():
                self.forget(key)
                return None
        
        return json.loads(row["value"])

    def forget(self, key: str) -> None:
        """
        Delete a memory entry.
        
        Args:
            key: Key to delete
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM memory WHERE key = ?", (key,))
        conn.commit()

    def add_source(self, url: str, domain: str, quality: float = 0.5) -> None:
        """
        Add or update a discovered source URL.
        
        Args:
            url: The source URL
            domain: Domain this source belongs to
            quality: Initial quality score (0.0-1.0)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO discovered_sources (url, domain, quality, last_used)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                domain = excluded.domain,
                last_used = excluded.last_used
        """, (url, domain, quality, datetime.utcnow().isoformat()))
        
        conn.commit()

    def get_sources(self, domain: str) -> list[dict]:
        """
        Get all sources for a domain, sorted by quality descending.
        
        Args:
            domain: Domain to get sources for
            
        Returns:
            List of source dictionaries with url, domain, quality, etc.
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM discovered_sources
            WHERE domain = ?
            ORDER BY quality DESC
        """, (domain,))
        
        return [dict(row) for row in cursor.fetchall()]

    def update_source_stats(self, url: str, success: bool) -> None:
        """
        Update success/fail counts for a source.
        
        Args:
            url: Source URL to update
            success: Whether the operation was successful
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if success:
            cursor.execute("""
                UPDATE discovered_sources
                SET success_count = success_count + 1,
                    last_used = ?,
                    quality = MIN(1.0, quality + 0.05)
                WHERE url = ?
            """, (datetime.utcnow().isoformat(), url))
        else:
            cursor.execute("""
                UPDATE discovered_sources
                SET fail_count = fail_count + 1,
                    last_used = ?,
                    quality = MAX(0.0, quality - 0.1)
                WHERE url = ?
            """, (datetime.utcnow().isoformat(), url))
        
        conn.commit()

    def get_best_sources(self, domain: str, limit: int = 10) -> list[dict]:
        """
        Get the top sources for a domain by quality score.
        
        Args:
            domain: Domain to get sources for
            limit: Maximum number of sources to return
            
        Returns:
            List of top source dictionaries
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM discovered_sources
            WHERE domain = ? AND fail_count < 3
            ORDER BY quality DESC
            LIMIT ?
        """, (domain, limit))
        
        return [dict(row) for row in cursor.fetchall()]

    def clear_expired(self) -> int:
        """
        Remove expired memory entries.
        
        Returns:
            Number of entries removed
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM memory
            WHERE expires_at IS NOT NULL
            AND expires_at < ?
        """, (datetime.utcnow().isoformat(),))
        
        deleted = cursor.rowcount
        conn.commit()
        return deleted

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
