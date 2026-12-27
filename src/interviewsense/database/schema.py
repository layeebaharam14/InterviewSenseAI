"""SQLite schema definition and idempotent initialisation for InterviewSense AI.

Tables:
- ``users``: Registered user accounts (password hashes only, never plain text).
- ``interview_sessions``: Individual HR or Technical interview sessions per user.
- ``interview_answers``: Per-question answers, scores, and feedback per session.

Initialisation uses ``CREATE TABLE IF NOT EXISTS`` and ``CREATE INDEX IF NOT EXISTS``
so existing data is never dropped or overwritten when the application starts.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Optional

from .connection import DatabaseError, PathLike, resolve_db_path, use_connection

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

CREATE_USERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
"""

CREATE_INTERVIEW_SESSIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS interview_sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    interview_type TEXT NOT NULL CHECK (interview_type IN ('HR', 'Technical')),
    interview_date TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    total_score REAL CHECK (total_score IS NULL OR (total_score >= 0 AND total_score <= 100)),
    feedback_summary TEXT,
    status TEXT NOT NULL DEFAULT 'in_progress'
        CHECK (status IN ('in_progress', 'completed', 'cancelled')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    run_id TEXT,
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
);
"""

CREATE_INTERVIEW_ANSWERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS interview_answers (
    answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    question TEXT NOT NULL CHECK (length(trim(question)) > 0),
    submitted_answer TEXT,
    score REAL CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    feedback TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (session_id) REFERENCES interview_sessions (session_id) ON DELETE CASCADE
);
"""

CREATE_INDEXES_SQL = (
    """
    CREATE INDEX IF NOT EXISTS idx_interview_sessions_user_id
        ON interview_sessions (user_id);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_interview_sessions_user_date
        ON interview_sessions (user_id, interview_date DESC);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_interview_sessions_type
        ON interview_sessions (interview_type);
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_interview_sessions_user_type_run_id
        ON interview_sessions (user_id, interview_type, run_id)
        WHERE run_id IS NOT NULL;
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_interview_answers_session_id
        ON interview_answers (session_id);
    """,
)

SCHEMA_TABLES = ("users", "interview_sessions", "interview_answers")


def _migrate_schema(active_conn: sqlite3.Connection) -> None:
    """Apply backward-compatible schema migrations without deleting data."""
    rows = active_conn.execute("PRAGMA table_info(interview_sessions);").fetchall()
    existing_columns = {row["name"] for row in rows}
    if "run_id" not in existing_columns:
        active_conn.execute("ALTER TABLE interview_sessions ADD COLUMN run_id TEXT;")
        logger.info("Migrated interview_sessions: added nullable run_id column.")


def initialize_database(
    db_path: Optional[PathLike] = None,
    *,
    conn: Optional[sqlite3.Connection] = None,
) -> Path:
    """Create the SQLite database file, required tables, and indexes if missing.

    Safe to call repeatedly on application startup: applies backward-compatible
    migrations and preserves all existing tables and rows.
    """
    resolved_path = resolve_db_path(db_path)

    try:
        with use_connection(conn=conn, db_path=resolved_path) as active_conn:
            active_conn.execute("PRAGMA foreign_keys = ON;")
            active_conn.execute(CREATE_USERS_TABLE_SQL)
            active_conn.execute(CREATE_INTERVIEW_SESSIONS_TABLE_SQL)
            active_conn.execute(CREATE_INTERVIEW_ANSWERS_TABLE_SQL)
            _migrate_schema(active_conn)
            for index_sql in CREATE_INDEXES_SQL:
                active_conn.execute(index_sql)
            active_conn.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)};")
        logger.debug("Database schema initialized (version %s).", SCHEMA_VERSION)
        return resolved_path
    except sqlite3.Error as exc:
        logger.error("Failed to initialize database schema at %s", resolved_path)
        raise DatabaseError(
            f"Unable to initialize database schema at '{resolved_path}'."
        ) from exc


def get_table_names(
    db_path: Optional[PathLike] = None,
    *,
    conn: Optional[sqlite3.Connection] = None,
) -> list[str]:
    """Return sorted user-defined table names present in the database."""
    query = """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name ASC;
    """
    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            rows = active_conn.execute(query).fetchall()
        return [row["name"] for row in rows]
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to read table metadata.") from exc


def get_index_names(
    db_path: Optional[PathLike] = None,
    *,
    conn: Optional[sqlite3.Connection] = None,
) -> list[str]:
    """Return sorted explicit index names present in the database."""
    query = """
        SELECT name
        FROM sqlite_master
        WHERE type = 'index' AND name NOT LIKE 'sqlite_%'
        ORDER BY name ASC;
    """
    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            rows = active_conn.execute(query).fetchall()
        return [row["name"] for row in rows]
    except sqlite3.Error as exc:
        raise DatabaseError("Unable to read index metadata.") from exc


def get_table_columns(
    table_name: str,
    db_path: Optional[PathLike] = None,
    *,
    conn: Optional[sqlite3.Connection] = None,
) -> list[dict]:
    """Return ``PRAGMA table_info`` rows for a known schema table."""
    if table_name not in SCHEMA_TABLES:
        raise ValueError(
            f"Unknown table '{table_name}'. Expected one of: {', '.join(SCHEMA_TABLES)}."
        )
    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            rows = active_conn.execute(f"PRAGMA table_info({table_name});").fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error as exc:
        raise DatabaseError(f"Unable to inspect columns for '{table_name}'.") from exc
