"""SQLite connection management for InterviewSense AI.

Provides configurable, transaction-safe SQLite connections with foreign-key
enforcement enabled on every connection.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Union

logger = logging.getLogger(__name__)

PathLike = Union[str, Path]

# Environment variable allowing callers/tests/deployments to override the DB path.
DB_PATH_ENV_VAR = "INTERVIEWSENSE_DB_PATH"

# Project root: <root>/src/interviewsense/database/connection.py -> parents[3]
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = _PROJECT_ROOT / "data" / "interviewsense.db"

DEFAULT_TIMEOUT_SECONDS = 5.0
DEFAULT_BUSY_TIMEOUT_MS = 5000


class DatabaseError(Exception):
    """Base exception for InterviewSense AI database errors."""


class DuplicateEmailError(DatabaseError):
    """Raised when attempting to register or assign an already-used email."""


class DuplicateRunError(DatabaseError):
    """Raised when an interview session with the same (user_id, interview_type, run_id) exists."""


class RecordNotFoundError(DatabaseError):
    """Raised when a required database record does not exist or is inaccessible."""


def get_default_db_path() -> Path:
    """Return the default SQLite database file path.

    Honours the ``INTERVIEWSENSE_DB_PATH`` environment variable if set;
    otherwise returns ``<project_root>/data/interviewsense.db``.
    """
    env_path = os.environ.get(DB_PATH_ENV_VAR)
    if env_path and env_path.strip():
        return Path(env_path.strip()).expanduser().resolve()
    return DEFAULT_DB_PATH


def resolve_db_path(db_path: Optional[PathLike] = None) -> Path:
    """Resolve an explicit or default database path to a ``Path`` object."""
    if db_path is None:
        return get_default_db_path()
    path_str = str(db_path).strip()
    if not path_str:
        raise ValueError("Database path cannot be empty.")
    return Path(path_str).expanduser().resolve()


def _ensure_parent_directory(resolved_path: Path) -> None:
    """Create the parent directory for the SQLite file if it does not exist."""
    try:
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.error("Failed to create database directory: %s", resolved_path.parent)
        raise DatabaseError(
            f"Unable to create database directory '{resolved_path.parent}'."
        ) from exc


def get_connection(
    db_path: Optional[PathLike] = None,
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> sqlite3.Connection:
    """Open and configure a SQLite connection.

    Ensures the target directory exists, sets ``sqlite3.Row`` as the row
    factory, enforces foreign keys via ``PRAGMA foreign_keys = ON``, and sets
    a busy timeout for safer concurrent access.

    Callers using this function directly are responsible for committing or
    rolling back transactions and closing the returned connection. Prefer
    :func:`db_connection` for automatic transaction and lifecycle management.
    """
    resolved_path = resolve_db_path(db_path)
    _ensure_parent_directory(resolved_path)

    try:
        conn = sqlite3.connect(str(resolved_path), timeout=timeout)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {int(DEFAULT_BUSY_TIMEOUT_MS)};")
        return conn
    except sqlite3.Error as exc:
        logger.error("Failed to open SQLite connection at %s", resolved_path)
        raise DatabaseError(
            f"Unable to connect to database at '{resolved_path}'."
        ) from exc


@contextmanager
def db_connection(
    db_path: Optional[PathLike] = None,
    *,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a configured SQLite connection.

    Commits the transaction cleanly on normal exit, rolls back on any
    exception, and always closes the connection afterward.
    """
    conn = get_connection(db_path, timeout=timeout)
    try:
        yield conn
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except sqlite3.Error:
            logger.exception("Failed to roll back SQLite transaction.")
        raise
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            logger.exception("Failed to close SQLite connection.")


@contextmanager
def use_connection(
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[PathLike] = None,
) -> Iterator[sqlite3.Connection]:
    """Reuse an existing connection if provided, otherwise open a scoped one.

    When ``conn`` is supplied, this context manager enables foreign-key
    enforcement on it and leaves commit/rollback/close responsibility with the
    caller so multiple operations can participate in a single transaction.
    """
    if conn is not None:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        return

    with db_connection(db_path) as managed_conn:
        yield managed_conn
