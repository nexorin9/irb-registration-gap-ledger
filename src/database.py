"""
Database Module - SQLite History Storage for IRB Registration Gap Ledger

Provides database operations for storing and querying comparison history records.
"""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class Database:
    """SQLite database handler for comparison history."""

    def __init__(self, db_path: str):
        """
        Initialize database handler.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._ensure_dir_exists()

    def _ensure_dir_exists(self) -> None:
        """Ensure the database directory exists."""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    def init_db(self) -> None:
        """Initialize database schema (create tables if not exist)."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS comparison_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reg_id TEXT NOT NULL,
                reg_type TEXT NOT NULL,
                doc_filename TEXT,
                doc_path TEXT,
                gap_count INTEGER,
                gap_summary TEXT,
                reg_info_json TEXT,
                gaps_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_reg_id ON comparison_history(reg_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_created_at ON comparison_history(created_at)
        """)

        conn.commit()
        conn.close()

        logger.info(f"[database] Database initialized: {self.db_path}")

    def store_comparison(
        self,
        reg_id: str,
        reg_type: str,
        doc_filename: Optional[str],
        doc_path: Optional[str],
        reg_info: Dict[str, Any],
        gaps: List[Dict[str, Any]],
        stats: Dict[str, Any]
    ) -> int:
        """
        Store a comparison record in the database.

        Args:
            reg_id: Registration ID (NCT or ChiCTR)
            reg_type: Type of registration ("nct" or "chictr")
            doc_filename: Original document filename
            doc_path: Path to stored document
            reg_info: Registration information dict
            gaps: List of gap records
            stats: Statistics summary dict

        Returns:
            The row ID of the inserted record
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO comparison_history
            (reg_id, reg_type, doc_filename, doc_path, gap_count, gap_summary,
             reg_info_json, gaps_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            reg_id,
            reg_type,
            doc_filename,
            doc_path,
            len(gaps),
            json.dumps(stats, ensure_ascii=False),
            json.dumps(reg_info, ensure_ascii=False),
            json.dumps(gaps, ensure_ascii=False),
        ))

        row_id = cursor.lastrowid
        conn.commit()
        conn.close()

        logger.info(f"[database] Stored comparison record: {reg_id}, row_id={row_id}")
        return row_id

    def get_history(
        self,
        reg_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get comparison history records.

        Args:
            reg_id: Optional registration ID to filter by
            limit: Maximum number of records to return (default 50)

        Returns:
            List of history records as dicts
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        if reg_id:
            cursor.execute("""
                SELECT id, reg_id, reg_type, doc_filename, doc_path,
                       gap_count, gap_summary, created_at
                FROM comparison_history
                WHERE reg_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (reg_id, limit))
        else:
            cursor.execute("""
                SELECT id, reg_id, reg_type, doc_filename, doc_path,
                       gap_count, gap_summary, created_at
                FROM comparison_history
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))

        rows = cursor.fetchall()
        conn.close()

        records = []
        for row in rows:
            records.append({
                "id": row["id"],
                "reg_id": row["reg_id"],
                "reg_type": row["reg_type"],
                "doc_filename": row["doc_filename"],
                "doc_path": row["doc_path"],
                "gap_count": row["gap_count"],
                "gap_summary": json.loads(row["gap_summary"]) if row["gap_summary"] else {},
                "created_at": row["created_at"],
            })

        logger.debug(f"[database] Retrieved {len(records)} history records")
        return records

    def get_gap_detail(self, reg_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the most recent gap detail for a registration ID.

        Args:
            reg_id: Registration ID to look up

        Returns:
            Dict containing reg_info, gaps, stats, and created_at, or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT reg_info_json, gaps_json, gap_summary, created_at
            FROM comparison_history
            WHERE reg_id = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (reg_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            logger.debug(f"[database] No gap detail found for reg_id: {reg_id}")
            return None

        return {
            "reg_info": json.loads(row["reg_info_json"]),
            "gaps": json.loads(row["gaps_json"]),
            "stats": json.loads(row["gap_summary"]) if row["gap_summary"] else {},
            "created_at": row["created_at"],
        }

    def delete_history(self, reg_id: Optional[str] = None, before_date: Optional[str] = None) -> int:
        """
        Delete history records.

        Args:
            reg_id: Optional registration ID to delete (deletes all if None)
            before_date: Optional date string (YYYY-MM-DD) to delete records before this date

        Returns:
            Number of records deleted
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if reg_id:
            cursor.execute("DELETE FROM comparison_history WHERE reg_id = ?", (reg_id,))
        elif before_date:
            cursor.execute("DELETE FROM comparison_history WHERE created_at < ?", (before_date,))
        else:
            cursor.execute("DELETE FROM comparison_history")

        count = cursor.rowcount
        conn.commit()
        conn.close()

        logger.info(f"[database] Deleted {count} history records")
        return count

    def get_total_count(self) -> int:
        """
        Get total count of history records.

        Returns:
            Total number of records in the database
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM comparison_history")
        count = cursor.fetchone()[0]
        conn.close()
        return count


# Module-level convenience functions for backward compatibility
_default_db: Optional[Database] = None


def get_default_database() -> Database:
    """Get or create the default database instance."""
    global _default_db
    if _default_db is None:
        from pathlib import Path
        # Import settings from web_app or use default
        import os
        project_root = Path(__file__).parent.parent
        data_dir = project_root / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = str(data_dir / "history.db")
        _default_db = Database(db_path)
        _default_db.init_db()
    return _default_db


def init_db(db_path: str) -> None:
    """Initialize database at the given path."""
    db = Database(db_path)
    db.init_db()


def store_comparison(
    reg_id: str,
    reg_type: str,
    doc_filename: Optional[str],
    doc_path: Optional[str],
    reg_info: Dict[str, Any],
    gaps: List[Dict[str, Any]],
    stats: Dict[str, Any]
) -> int:
    """Store a comparison record using the default database."""
    return get_default_database().store_comparison(
        reg_id, reg_type, doc_filename, doc_path, reg_info, gaps, stats
    )


def get_history(reg_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """Get history records from the default database."""
    return get_default_database().get_history(reg_id, limit)


def get_gap_detail(reg_id: str) -> Optional[Dict[str, Any]]:
    """Get gap detail from the default database."""
    return get_default_database().get_gap_detail(reg_id)
