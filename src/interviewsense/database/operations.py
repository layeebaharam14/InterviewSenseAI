"""Reusable parameterised CRUD operations for InterviewSense AI SQLite storage.

Security & integrity conventions:
- Every SQL statement uses ``?`` parameter placeholders.
- Plain-text passwords must never be passed to or stored in this layer; callers
  are responsible for hashing passwords prior to calling ``add_user`` or
  ``update_user``.
- ``password_hash`` is never logged and is omitted from returned user records
  unless ``include_password_hash=True`` is explicitly requested.
- ``user_id`` ownership checks prevent cross-user reads or updates when provided.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from .connection import (
    DatabaseError,
    DuplicateEmailError,
    DuplicateRunError,
    PathLike,
    RecordNotFoundError,
    use_connection,
)

logger = logging.getLogger(__name__)

VALID_INTERVIEW_TYPES = ("HR", "Technical")
VALID_SESSION_STATUSES = ("in_progress", "completed", "cancelled")

_USER_PUBLIC_COLUMNS = "user_id, name, email, created_at, updated_at"
_USER_ALL_COLUMNS = "user_id, name, email, password_hash, created_at, updated_at"

_UNSET: Any = object()


def _utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_required_text(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _normalize_email(email: str) -> str:
    normalized = _normalize_required_text(email, "email").lower()
    if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
        raise ValueError("email must be a valid email address.")
    return normalized


def _validate_password_hash(password_hash: str) -> str:
    if not isinstance(password_hash, str) or not password_hash.strip():
        raise ValueError("password_hash must be a non-empty hashed string.")
    return password_hash


def _validate_interview_type(interview_type: str) -> str:
    if not isinstance(interview_type, str):
        raise ValueError("interview_type must be 'HR' or 'Technical'.")
    cleaned = interview_type.strip().lower()
    if cleaned == "hr":
        return "HR"
    if cleaned == "technical":
        return "Technical"
    raise ValueError(
        f"Invalid interview_type '{interview_type}'. Expected one of: {', '.join(VALID_INTERVIEW_TYPES)}."
    )


def _validate_status(status: str) -> str:
    if not isinstance(status, str) or status.strip() not in VALID_SESSION_STATUSES:
        raise ValueError(
            f"Invalid status '{status}'. Expected one of: {', '.join(VALID_SESSION_STATUSES)}."
        )
    return status.strip()


def _validate_score(score: Optional[float], field_name: str = "score") -> Optional[float]:
    if score is None:
        return None
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError(f"{field_name} must be a number between 0 and 100, or None.")
    score_float = float(score)
    if score_float < 0.0 or score_float > 100.0:
        raise ValueError(f"{field_name} must be between 0 and 100.")
    return score_float


def _validate_positive_id(value: int, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer.")
    return value


def _user_columns(include_password_hash: bool) -> str:
    return _USER_ALL_COLUMNS if include_password_hash else _USER_PUBLIC_COLUMNS


def _is_unique_email_error(exc: sqlite3.IntegrityError) -> bool:
    msg = str(exc).lower()
    return "unique constraint failed" in msg and "users.email" in msg


def _is_unique_run_error(exc: sqlite3.IntegrityError) -> bool:
    msg = str(exc).lower()
    return (
        "unique constraint failed" in msg
        and "interview_sessions.run_id" in msg
    )


# ---------------------------------------------------------------------------
# User Operations
# ---------------------------------------------------------------------------


def add_user(
    name: str,
    email: str,
    password_hash: str,
    *,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> dict[str, Any]:
    """Insert a new user record and return the public user fields.

    ``password_hash`` must already be hashed using a secure password hashing
    algorithm; never pass plain-text passwords.
    """
    clean_name = _normalize_required_text(name, "name")
    clean_email = _normalize_email(email)
    clean_hash = _validate_password_hash(password_hash)
    timestamp = _utc_now_iso()

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            cursor = active_conn.execute(
                """
                INSERT INTO users (name, email, password_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (clean_name, clean_email, clean_hash, timestamp, timestamp),
            )
            user_id = cursor.lastrowid
            row = active_conn.execute(
                f"SELECT {_USER_PUBLIC_COLUMNS} FROM users WHERE user_id = ?;",
                (user_id,),
            ).fetchone()
        logger.debug("Created user record with user_id=%s.", user_id)
        return dict(row)
    except sqlite3.IntegrityError as exc:
        if _is_unique_email_error(exc):
            raise DuplicateEmailError("A user with this email already exists.") from exc
        raise DatabaseError("Unable to create user due to a constraint violation.") from exc
    except sqlite3.Error as exc:
        logger.error("Database error while adding user.")
        raise DatabaseError("Unable to create user.") from exc


def get_user_by_id(
    user_id: int,
    *,
    include_password_hash: bool = False,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a single user by ``user_id``, or ``None`` if not found."""
    clean_user_id = _validate_positive_id(user_id, "user_id")
    columns = _user_columns(include_password_hash)

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            row = active_conn.execute(
                f"SELECT {columns} FROM users WHERE user_id = ?;",
                (clean_user_id,),
            ).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error as exc:
        logger.error("Database error while fetching user_id=%s.", clean_user_id)
        raise DatabaseError("Unable to retrieve user by ID.") from exc


def get_user_by_email(
    email: str,
    *,
    include_password_hash: bool = False,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a single user by email (case-insensitive), or ``None`` if missing."""
    clean_email = _normalize_email(email)
    columns = _user_columns(include_password_hash)

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            row = active_conn.execute(
                f"SELECT {columns} FROM users WHERE email = ? COLLATE NOCASE;",
                (clean_email,),
            ).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error as exc:
        logger.error("Database error while fetching user by email.")
        raise DatabaseError("Unable to retrieve user by email.") from exc


def update_user(
    user_id: int,
    *,
    name: Optional[str] = None,
    email: Optional[str] = None,
    password_hash: Optional[str] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Update allowed fields on an existing user and refresh ``updated_at``.

    Returns the updated public user dict, or ``None`` if ``user_id`` does not exist.
    Raises ``ValueError`` if no fields are provided or inputs are invalid.
    """
    clean_user_id = _validate_positive_id(user_id, "user_id")
    updates: list[str] = []
    params: list[Any] = []

    if name is not None:
        updates.append("name = ?")
        params.append(_normalize_required_text(name, "name"))
    if email is not None:
        updates.append("email = ?")
        params.append(_normalize_email(email))
    if password_hash is not None:
        updates.append("password_hash = ?")
        params.append(_validate_password_hash(password_hash))

    if not updates:
        raise ValueError("At least one field (name, email, password_hash) must be provided.")

    updates.append("updated_at = ?")
    params.append(_utc_now_iso())
    params.append(clean_user_id)

    sql = f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?;"

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            cursor = active_conn.execute(sql, params)
            if cursor.rowcount == 0:
                return None
            row = active_conn.execute(
                f"SELECT {_USER_PUBLIC_COLUMNS} FROM users WHERE user_id = ?;",
                (clean_user_id,),
            ).fetchone()
        logger.debug("Updated user record with user_id=%s.", clean_user_id)
        return dict(row) if row is not None else None
    except sqlite3.IntegrityError as exc:
        if _is_unique_email_error(exc):
            raise DuplicateEmailError("A user with this email already exists.") from exc
        raise DatabaseError("Unable to update user due to a constraint violation.") from exc
    except sqlite3.Error as exc:
        logger.error("Database error while updating user_id=%s.", clean_user_id)
        raise DatabaseError("Unable to update user.") from exc


# ---------------------------------------------------------------------------
# Interview Session Operations
# ---------------------------------------------------------------------------


def create_interview_session(
    user_id: int,
    interview_type: str,
    *,
    interview_date: Optional[str] = None,
    status: str = "in_progress",
    total_score: Optional[float] = None,
    feedback_summary: Optional[str] = None,
    run_id: Optional[str] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> dict[str, Any]:
    """Create a new interview session belonging to ``user_id``."""
    clean_user_id = _validate_positive_id(user_id, "user_id")
    clean_type = _validate_interview_type(interview_type)
    clean_status = _validate_status(status)
    clean_score = _validate_score(total_score, "total_score")
    clean_run_id = (
        _normalize_required_text(run_id, "run_id") if run_id is not None else None
    )
    created_at = _utc_now_iso()
    clean_date = (
        _normalize_required_text(interview_date, "interview_date")
        if interview_date is not None
        else created_at
    )

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            cursor = active_conn.execute(
                """
                INSERT INTO interview_sessions (
                    user_id, interview_type, interview_date,
                    total_score, feedback_summary, status, created_at, run_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    clean_user_id,
                    clean_type,
                    clean_date,
                    clean_score,
                    feedback_summary,
                    clean_status,
                    created_at,
                    clean_run_id,
                ),
            )
            session_id = cursor.lastrowid
            row = active_conn.execute(
                "SELECT * FROM interview_sessions WHERE session_id = ?;",
                (session_id,),
            ).fetchone()
        logger.debug(
            "Created interview session_id=%s for user_id=%s (%s).",
            session_id,
            clean_user_id,
            clean_type,
        )
        return dict(row)
    except sqlite3.IntegrityError as exc:
        if _is_unique_run_error(exc):
            raise DuplicateRunError(
                "An interview session with this run_id already exists for this user and type."
            ) from exc
        raise DatabaseError(
            "Unable to create interview session: invalid user reference or constraint violation."
        ) from exc
    except sqlite3.Error as exc:
        logger.error("Database error while creating interview session.")
        raise DatabaseError("Unable to create interview session.") from exc


def get_interview_session_by_run_id(
    user_id: int,
    interview_type: str,
    run_id: str,
    *,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a user-scoped interview session by its persistent ``run_id``."""
    clean_user_id = _validate_positive_id(user_id, "user_id")
    clean_type = _validate_interview_type(interview_type)
    clean_run_id = _normalize_required_text(run_id, "run_id")

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            row = active_conn.execute(
                """
                SELECT * FROM interview_sessions
                WHERE user_id = ? AND interview_type = ? AND run_id = ?;
                """,
                (clean_user_id, clean_type, clean_run_id),
            ).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error as exc:
        logger.error("Database error while retrieving session by run_id.")
        raise DatabaseError("Unable to retrieve interview session by run_id.") from exc


def get_interview_session_by_id(
    session_id: int,
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a single interview session, optionally verifying ownership."""
    clean_session_id = _validate_positive_id(session_id, "session_id")
    params: list[Any] = [clean_session_id]
    where = "session_id = ?"

    if user_id is not None:
        where += " AND user_id = ?"
        params.append(_validate_positive_id(user_id, "user_id"))

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            row = active_conn.execute(
                f"SELECT * FROM interview_sessions WHERE {where};",
                params,
            ).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.Error as exc:
        logger.error("Database error while retrieving session_id=%s.", clean_session_id)
        raise DatabaseError("Unable to retrieve interview session.") from exc


def get_interview_sessions(
    user_id: Optional[int] = None,
    *,
    interview_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> list[dict[str, Any]]:
    """Retrieve interview sessions ordered by most recent first.

    Filter by ``user_id``, ``interview_type``, and/or ``status`` as needed.
    """
    clauses: list[str] = []
    params: list[Any] = []

    if user_id is not None:
        clauses.append("user_id = ?")
        params.append(_validate_positive_id(user_id, "user_id"))
    if interview_type is not None:
        clauses.append("interview_type = ?")
        params.append(_validate_interview_type(interview_type))
    if status is not None:
        clauses.append("status = ?")
        params.append(_validate_status(status))

    sql = "SELECT * FROM interview_sessions"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY interview_date DESC, session_id DESC"

    if limit is not None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer.")
        sql += " LIMIT ?"
        params.append(limit)
    sql += ";"

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            rows = active_conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error as exc:
        logger.error("Database error while listing interview sessions.")
        raise DatabaseError("Unable to retrieve interview sessions.") from exc


def update_interview_session(
    session_id: int,
    *,
    user_id: Optional[int] = None,
    total_score: Any = _UNSET,
    feedback_summary: Any = _UNSET,
    status: Any = _UNSET,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Update score, feedback summary, and/or status for an interview session.

    When ``user_id`` is provided, the update only matches sessions owned by that
    user, preventing accidental cross-user modification.
    """
    clean_session_id = _validate_positive_id(session_id, "session_id")
    updates: list[str] = []
    params: list[Any] = []

    if total_score is not _UNSET:
        updates.append("total_score = ?")
        params.append(_validate_score(total_score, "total_score"))
    if feedback_summary is not _UNSET:
        updates.append("feedback_summary = ?")
        params.append(feedback_summary)
    if status is not _UNSET:
        updates.append("status = ?")
        params.append(_validate_status(status))

    if not updates:
        raise ValueError(
            "At least one field (total_score, feedback_summary, status) must be provided."
        )

    where = "session_id = ?"
    params.append(clean_session_id)

    if user_id is not None:
        where += " AND user_id = ?"
        params.append(_validate_positive_id(user_id, "user_id"))

    sql = f"UPDATE interview_sessions SET {', '.join(updates)} WHERE {where};"

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            cursor = active_conn.execute(sql, params)
            if cursor.rowcount == 0:
                return None
            row = active_conn.execute(
                "SELECT * FROM interview_sessions WHERE session_id = ?;",
                (clean_session_id,),
            ).fetchone()
        logger.debug("Updated interview session_id=%s.", clean_session_id)
        return dict(row) if row is not None else None
    except sqlite3.IntegrityError as exc:
        raise DatabaseError(
            "Unable to update interview session due to a constraint violation."
        ) from exc
    except sqlite3.Error as exc:
        logger.error("Database error while updating session_id=%s.", clean_session_id)
        raise DatabaseError("Unable to update interview session.") from exc


# ---------------------------------------------------------------------------
# Interview Answer Operations
# ---------------------------------------------------------------------------


def save_interview_answer(
    session_id: int,
    question: str,
    submitted_answer: Optional[str] = None,
    *,
    score: Optional[float] = None,
    feedback: Optional[str] = None,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> dict[str, Any]:
    """Insert an interview answer record linked to ``session_id``.

    If ``user_id`` is provided, verifies that ``session_id`` belongs to that
    user before inserting.
    """
    clean_session_id = _validate_positive_id(session_id, "session_id")
    clean_question = _normalize_required_text(question, "question")
    clean_score = _validate_score(score, "score")
    created_at = _utc_now_iso()

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            if user_id is not None:
                clean_user_id = _validate_positive_id(user_id, "user_id")
                owner = active_conn.execute(
                    "SELECT 1 FROM interview_sessions WHERE session_id = ? AND user_id = ?;",
                    (clean_session_id, clean_user_id),
                ).fetchone()
                if owner is None:
                    raise RecordNotFoundError(
                        "Interview session not found for the specified user."
                    )

            cursor = active_conn.execute(
                """
                INSERT INTO interview_answers (
                    session_id, question, submitted_answer, score, feedback, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    clean_session_id,
                    clean_question,
                    submitted_answer,
                    clean_score,
                    feedback,
                    created_at,
                ),
            )
            answer_id = cursor.lastrowid
            row = active_conn.execute(
                "SELECT * FROM interview_answers WHERE answer_id = ?;",
                (answer_id,),
            ).fetchone()
        logger.debug(
            "Saved interview answer_id=%s for session_id=%s.",
            answer_id,
            clean_session_id,
        )
        return dict(row)
    except RecordNotFoundError:
        raise
    except sqlite3.IntegrityError as exc:
        raise DatabaseError(
            "Unable to save interview answer: invalid session reference or constraint violation."
        ) from exc
    except sqlite3.Error as exc:
        logger.error("Database error while saving answer for session_id=%s.", clean_session_id)
        raise DatabaseError("Unable to save interview answer.") from exc


def get_session_answers(
    session_id: int,
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> list[dict[str, Any]]:
    """Retrieve all answers for ``session_id`` ordered chronologically.

    When ``user_id`` is provided, only answers belonging to a session owned by
    that user are returned.
    """
    clean_session_id = _validate_positive_id(session_id, "session_id")

    if user_id is not None:
        clean_user_id = _validate_positive_id(user_id, "user_id")
        sql = """
            SELECT a.*
            FROM interview_answers AS a
            INNER JOIN interview_sessions AS s ON s.session_id = a.session_id
            WHERE a.session_id = ? AND s.user_id = ?
            ORDER BY a.answer_id ASC;
        """
        params: tuple[Any, ...] = (clean_session_id, clean_user_id)
    else:
        sql = """
            SELECT *
            FROM interview_answers
            WHERE session_id = ?
            ORDER BY answer_id ASC;
        """
        params = (clean_session_id,)

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            rows = active_conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error as exc:
        logger.error("Database error while fetching answers for session_id=%s.", clean_session_id)
        raise DatabaseError("Unable to retrieve answers for interview session.") from exc


def update_interview_answer(
    answer_id: int,
    *,
    user_id: Optional[int] = None,
    submitted_answer: Any = _UNSET,
    score: Any = _UNSET,
    feedback: Any = _UNSET,
    db_path: Optional[PathLike] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[dict[str, Any]]:
    """Update answer text, score, and/or feedback on an existing answer record.

    When ``user_id`` is provided, verifies the parent session belongs to that
    user before applying the update.
    """
    clean_answer_id = _validate_positive_id(answer_id, "answer_id")
    updates: list[str] = []
    params: list[Any] = []

    if submitted_answer is not _UNSET:
        updates.append("submitted_answer = ?")
        params.append(submitted_answer)
    if score is not _UNSET:
        updates.append("score = ?")
        params.append(_validate_score(score, "score"))
    if feedback is not _UNSET:
        updates.append("feedback = ?")
        params.append(feedback)

    if not updates:
        raise ValueError(
            "At least one field (submitted_answer, score, feedback) must be provided."
        )

    where = "answer_id = ?"
    params.append(clean_answer_id)

    if user_id is not None:
        clean_user_id = _validate_positive_id(user_id, "user_id")
        where += (
            " AND session_id IN "
            "(SELECT session_id FROM interview_sessions WHERE user_id = ?)"
        )
        params.append(clean_user_id)

    sql = f"UPDATE interview_answers SET {', '.join(updates)} WHERE {where};"

    try:
        with use_connection(conn=conn, db_path=db_path) as active_conn:
            cursor = active_conn.execute(sql, params)
            if cursor.rowcount == 0:
                return None
            row = active_conn.execute(
                "SELECT * FROM interview_answers WHERE answer_id = ?;",
                (clean_answer_id,),
            ).fetchone()
        logger.debug("Updated interview answer_id=%s.", clean_answer_id)
        return dict(row) if row is not None else None
    except sqlite3.IntegrityError as exc:
        raise DatabaseError(
            "Unable to update interview answer due to a constraint violation."
        ) from exc
    except sqlite3.Error as exc:
        logger.error("Database error while updating answer_id=%s.", clean_answer_id)
        raise DatabaseError("Unable to update interview answer.") from exc
