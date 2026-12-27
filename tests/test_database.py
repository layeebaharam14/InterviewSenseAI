"""Unit tests for InterviewSense AI Phase 2 – SQLite Database Foundation.

All tests run against isolated temporary SQLite databases created via
``tempfile.TemporaryDirectory`` so real project data is never modified.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Ensure project root is importable regardless of working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    SCHEMA_TABLES,
    SCHEMA_VERSION,
    DatabaseError,
    DuplicateEmailError,
    DuplicateRunError,
    RecordNotFoundError,
    add_user,
    create_interview_session,
    db_connection,
    get_connection,
    get_default_db_path,
    get_index_names,
    get_interview_session_by_id,
    get_interview_session_by_run_id,
    get_interview_sessions,
    get_session_answers,
    get_table_columns,
    get_table_names,
    get_user_by_email,
    get_user_by_id,
    initialize_database,
    save_interview_answer,
    update_interview_answer,
    update_interview_session,
    update_user,
)


class TestDatabaseFoundation(unittest.TestCase):
    """Comprehensive tests for connection, schema, CRUD, integrity, and persistence."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "nested" / "test_interviewsense.db"
        initialize_database(self.db_path)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    # ------------------------------------------------------------------
    # Initialisation & Schema
    # ------------------------------------------------------------------

    def test_database_initialization_creates_file_and_version(self) -> None:
        self.assertTrue(self.db_path.exists())
        self.assertTrue(self.db_path.is_file())
        with db_connection(self.db_path) as conn:
            version = conn.execute("PRAGMA user_version;").fetchone()[0]
            fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(fk_enabled, 1)

    def test_tables_columns_and_indexes_created(self) -> None:
        tables = get_table_names(self.db_path)
        self.assertEqual(tables, sorted(SCHEMA_TABLES))

        user_cols = {col["name"] for col in get_table_columns("users", self.db_path)}
        self.assertEqual(
            user_cols,
            {"user_id", "name", "email", "password_hash", "created_at", "updated_at"},
        )

        session_cols = {
            col["name"] for col in get_table_columns("interview_sessions", self.db_path)
        }
        self.assertEqual(
            session_cols,
            {
                "session_id",
                "user_id",
                "interview_type",
                "interview_date",
                "total_score",
                "feedback_summary",
                "status",
                "created_at",
                "run_id",
            },
        )

        answer_cols = {
            col["name"] for col in get_table_columns("interview_answers", self.db_path)
        }
        self.assertEqual(
            answer_cols,
            {
                "answer_id",
                "session_id",
                "question",
                "submitted_answer",
                "score",
                "feedback",
                "created_at",
            },
        )

        indexes = set(get_index_names(self.db_path))
        self.assertTrue(
            {
                "idx_interview_sessions_user_id",
                "idx_interview_sessions_user_date",
                "idx_interview_sessions_type",
                "idx_interview_sessions_user_type_run_id",
                "idx_interview_answers_session_id",
            }.issubset(indexes)
        )

    def test_v1_to_v2_migration_preserves_rows_and_enforces_unique_run_id(self) -> None:
        legacy_path = Path(self._tmp_dir.name) / "legacy_v1.db"
        raw = sqlite3.connect(str(legacy_path))
        try:
            raw.execute("PRAGMA foreign_keys = ON;")
            raw.execute(
                """
                CREATE TABLE users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
                    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                );
                """
            )
            raw.execute(
                """
                CREATE TABLE interview_sessions (
                    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    interview_type TEXT NOT NULL CHECK (interview_type IN ('HR', 'Technical')),
                    interview_date TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
                    total_score REAL,
                    feedback_summary TEXT,
                    status TEXT NOT NULL DEFAULT 'in_progress',
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
                    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
                );
                """
            )
            raw.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?);",
                ("Legacy User", "legacy@example.com", "hash-legacy"),
            )
            raw.execute(
                "INSERT INTO interview_sessions (user_id, interview_type, total_score, status) VALUES (1, 'HR', 77.0, 'completed');"
            )
            raw.execute(
                "INSERT INTO interview_sessions (user_id, interview_type, total_score, status) VALUES (1, 'HR', 82.0, 'completed');"
            )
            raw.execute("PRAGMA user_version = 1;")
            raw.commit()
        finally:
            raw.close()

        # Run migration via initialize_database()
        initialize_database(legacy_path)

        # Both legacy rows preserved with run_id = NULL (no conflict between NULLs)
        sessions = get_interview_sessions(1, db_path=legacy_path)
        self.assertEqual(len(sessions), 2)
        self.assertTrue(all(s["run_id"] is None for s in sessions))

        # Unique run_id enforced per (user_id, interview_type)
        u2 = add_user("Second User", "second@example.com", "hash-2", db_path=legacy_path)
        s1 = create_interview_session(1, "HR", run_id="same-run", db_path=legacy_path)
        found = get_interview_session_by_run_id(1, "HR", "same-run", db_path=legacy_path)
        self.assertEqual(found["session_id"], s1["session_id"])

        with self.assertRaises(DuplicateRunError):
            create_interview_session(1, "HR", run_id="same-run", db_path=legacy_path)

        # Same run_id allowed for a different user or different interview_type
        s_other_type = create_interview_session(1, "Technical", run_id="same-run", db_path=legacy_path)
        s_other_user = create_interview_session(u2["user_id"], "HR", run_id="same-run", db_path=legacy_path)
        self.assertNotEqual(s1["session_id"], s_other_type["session_id"])
        self.assertNotEqual(s1["session_id"], s_other_user["session_id"])

    def test_reinitialization_preserves_existing_data(self) -> None:
        user = add_user("Alice", "alice@example.com", "pbkdf2:sha256:hash1", db_path=self.db_path)
        session = create_interview_session(user["user_id"], "HR", db_path=self.db_path)
        save_interview_answer(
            session["session_id"],
            "Tell me about yourself.",
            "I am a software engineer.",
            score=82.5,
            db_path=self.db_path,
        )

        # Calling initialize_database again must not delete or wipe any records.
        initialize_database(self.db_path)

        fetched_user = get_user_by_id(user["user_id"], db_path=self.db_path)
        self.assertIsNotNone(fetched_user)
        self.assertEqual(fetched_user["email"], "alice@example.com")
        self.assertEqual(len(get_interview_sessions(user["user_id"], db_path=self.db_path)), 1)
        self.assertEqual(len(get_session_answers(session["session_id"], db_path=self.db_path)), 1)

    def test_env_var_configures_default_db_path(self) -> None:
        custom_path = Path(self._tmp_dir.name) / "env_override.db"
        with mock.patch.dict(os.environ, {DB_PATH_ENV_VAR: str(custom_path)}):
            self.assertEqual(get_default_db_path(), custom_path.resolve())
            initialize_database()
            self.assertTrue(custom_path.exists())

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    def test_add_and_retrieve_user_by_id_and_email(self) -> None:
        created = add_user(
            "  Jane Doe  ",
            "  Jane.Doe@Example.com ",
            "hashed$secret$value",
            db_path=self.db_path,
        )
        self.assertIsInstance(created["user_id"], int)
        self.assertEqual(created["name"], "Jane Doe")
        self.assertEqual(created["email"], "jane.doe@example.com")
        self.assertNotIn("password_hash", created)

        by_id = get_user_by_id(created["user_id"], db_path=self.db_path)
        self.assertEqual(by_id, created)

        by_email = get_user_by_email("JANE.DOE@example.com", db_path=self.db_path)
        self.assertEqual(by_email, created)

        with_hash = get_user_by_email(
            "jane.doe@example.com", include_password_hash=True, db_path=self.db_path
        )
        self.assertEqual(with_hash["password_hash"], "hashed$secret$value")

        self.assertIsNone(get_user_by_id(9999, db_path=self.db_path))
        self.assertIsNone(get_user_by_email("missing@example.com", db_path=self.db_path))

    def test_duplicate_email_registration_prevented(self) -> None:
        add_user("Alice", "alice@example.com", "hash-a", db_path=self.db_path)
        with self.assertRaises(DuplicateEmailError):
            add_user("Alice Two", "ALICE@EXAMPLE.COM", "hash-b", db_path=self.db_path)

    def test_update_user_details_and_duplicate_email_guard(self) -> None:
        u1 = add_user("User One", "one@example.com", "hash-1", db_path=self.db_path)
        add_user("User Two", "two@example.com", "hash-2", db_path=self.db_path)

        updated = update_user(
            u1["user_id"],
            name="User One Updated",
            email="one.updated@example.com",
            db_path=self.db_path,
        )
        self.assertIsNotNone(updated)
        self.assertEqual(updated["name"], "User One Updated")
        self.assertEqual(updated["email"], "one.updated@example.com")
        self.assertNotIn("password_hash", updated)

        with self.assertRaises(DuplicateEmailError):
            update_user(u1["user_id"], email="TWO@example.com", db_path=self.db_path)

        self.assertIsNone(update_user(9999, name="Ghost", db_path=self.db_path))

    def test_password_hash_not_exposed_in_logs(self) -> None:
        secret_hash = "argon2id$super_secret_hash_should_never_log"
        with self.assertLogs("src.interviewsense.database", level=logging.DEBUG) as log_ctx:
            user = add_user("Log Test", "logtest@example.com", secret_hash, db_path=self.db_path)
            update_user(user["user_id"], password_hash=secret_hash + "_v2", db_path=self.db_path)
        combined = "\n".join(log_ctx.output)
        self.assertNotIn(secret_hash, combined)

    # ------------------------------------------------------------------
    # Interview Sessions & Answers
    # ------------------------------------------------------------------

    def test_create_session_and_insert_answers_with_nullables(self) -> None:
        user = add_user("Bob", "bob@example.com", "hash-bob", db_path=self.db_path)
        session = create_interview_session(user["user_id"], "Technical", db_path=self.db_path)
        self.assertEqual(session["interview_type"], "Technical")
        self.assertEqual(session["status"], "in_progress")
        self.assertIsNone(session["total_score"])
        self.assertIsNone(session["feedback_summary"])

        a1 = save_interview_answer(
            session["session_id"],
            "Explain ACID properties.",
            "Atomicity, Consistency, Isolation, Durability.",
            score=90,
            feedback="Clear and concise.",
            user_id=user["user_id"],
            db_path=self.db_path,
        )
        # Nullable answer, score, and feedback allowed when unavailable.
        a2 = save_interview_answer(
            session["session_id"],
            "Explain CAP theorem.",
            None,
            user_id=user["user_id"],
            db_path=self.db_path,
        )
        self.assertIsNone(a2["submitted_answer"])
        self.assertIsNone(a2["score"])
        self.assertIsNone(a2["feedback"])

        answers = get_session_answers(session["session_id"], db_path=self.db_path)
        self.assertEqual([a["answer_id"] for a in answers], [a1["answer_id"], a2["answer_id"]])

    def test_retrieve_interview_history_and_filters(self) -> None:
        u1 = add_user("Carol", "carol@example.com", "hash-c", db_path=self.db_path)
        u2 = add_user("Dave", "dave@example.com", "hash-d", db_path=self.db_path)

        s1 = create_interview_session(
            u1["user_id"],
            "HR",
            interview_date="2026-12-01T10:00:00Z",
            status="completed",
            total_score=78.0,
            db_path=self.db_path,
        )
        s2 = create_interview_session(
            u1["user_id"],
            "Technical",
            interview_date="2026-12-10T10:00:00Z",
            status="completed",
            total_score=88.5,
            db_path=self.db_path,
        )
        create_interview_session(
            u2["user_id"],
            "HR",
            interview_date="2026-12-15T10:00:00Z",
            db_path=self.db_path,
        )

        carol_all = get_interview_sessions(u1["user_id"], db_path=self.db_path)
        self.assertEqual([s["session_id"] for s in carol_all], [s2["session_id"], s1["session_id"]])

        carol_hr = get_interview_sessions(
            u1["user_id"], interview_type="hr", db_path=self.db_path
        )
        self.assertEqual([s["session_id"] for s in carol_hr], [s1["session_id"]])

        carol_limited = get_interview_sessions(
            u1["user_id"], status="completed", limit=1, db_path=self.db_path
        )
        self.assertEqual([s["session_id"] for s in carol_limited], [s2["session_id"]])

    def test_update_scores_and_feedback(self) -> None:
        user = add_user("Eve", "eve@example.com", "hash-e", db_path=self.db_path)
        session = create_interview_session(user["user_id"], "HR", db_path=self.db_path)
        answer = save_interview_answer(
            session["session_id"],
            "What is your greatest strength?",
            "Problem solving.",
            db_path=self.db_path,
        )

        updated_answer = update_interview_answer(
            answer["answer_id"],
            user_id=user["user_id"],
            score=76.5,
            feedback="Add a concrete example next time.",
            db_path=self.db_path,
        )
        self.assertEqual(updated_answer["score"], 76.5)
        self.assertEqual(updated_answer["feedback"], "Add a concrete example next time.")

        updated_session = update_interview_session(
            session["session_id"],
            user_id=user["user_id"],
            total_score=81.0,
            feedback_summary="Good confidence; strengthen storytelling.",
            status="completed",
            db_path=self.db_path,
        )
        self.assertEqual(updated_session["total_score"], 81.0)
        self.assertEqual(
            updated_session["feedback_summary"],
            "Good confidence; strengthen storytelling.",
        )
        self.assertEqual(updated_session["status"], "completed")

        # Explicitly clearing score back to None must work.
        cleared = update_interview_session(
            session["session_id"],
            user_id=user["user_id"],
            total_score=None,
            db_path=self.db_path,
        )
        self.assertIsNone(cleared["total_score"])

    # ------------------------------------------------------------------
    # Security, Ownership & Foreign Keys
    # ------------------------------------------------------------------

    def test_cross_user_access_prevented(self) -> None:
        owner = add_user("Owner", "owner@example.com", "hash-o", db_path=self.db_path)
        other = add_user("Other", "other@example.com", "hash-x", db_path=self.db_path)

        session = create_interview_session(owner["user_id"], "HR", db_path=self.db_path)
        answer = save_interview_answer(
            session["session_id"], "Q1", "A1", user_id=owner["user_id"], db_path=self.db_path
        )

        self.assertIsNone(
            get_interview_session_by_id(
                session["session_id"], user_id=other["user_id"], db_path=self.db_path
            )
        )
        self.assertEqual(
            get_session_answers(
                session["session_id"], user_id=other["user_id"], db_path=self.db_path
            ),
            [],
        )
        self.assertIsNone(
            update_interview_session(
                session["session_id"],
                user_id=other["user_id"],
                total_score=10.0,
                db_path=self.db_path,
            )
        )
        self.assertIsNone(
            update_interview_answer(
                answer["answer_id"],
                user_id=other["user_id"],
                score=5.0,
                db_path=self.db_path,
            )
        )
        with self.assertRaises(RecordNotFoundError):
            save_interview_answer(
                session["session_id"],
                "Injected Q",
                "Injected A",
                user_id=other["user_id"],
                db_path=self.db_path,
            )

    def test_foreign_key_constraints_and_cascade_delete(self) -> None:
        # Via operations layer
        with self.assertRaises(DatabaseError):
            create_interview_session(99999, "HR", db_path=self.db_path)
        with self.assertRaises(DatabaseError):
            save_interview_answer(99999, "Orphan question", "Answer", db_path=self.db_path)

        # Via raw SQLite connection from get_connection()
        conn = get_connection(self.db_path)
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO interview_sessions (user_id, interview_type) VALUES (?, ?);",
                    (99999, "HR"),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO interview_answers (session_id, question) VALUES (?, ?);",
                    (99999, "Orphan"),
                )
        finally:
            conn.close()

        # Verify ON DELETE CASCADE removes child sessions and answers.
        user = add_user("Cascade", "cascade@example.com", "hash-cas", db_path=self.db_path)
        session = create_interview_session(user["user_id"], "Technical", db_path=self.db_path)
        save_interview_answer(session["session_id"], "Q?", "A!", db_path=self.db_path)

        with db_connection(self.db_path) as active_conn:
            active_conn.execute("DELETE FROM users WHERE user_id = ?;", (user["user_id"],))

        self.assertIsNone(get_interview_session_by_id(session["session_id"], db_path=self.db_path))
        self.assertEqual(get_session_answers(session["session_id"], db_path=self.db_path), [])

    def test_validation_and_parameterized_query_safety(self) -> None:
        user = add_user(
            "O'Connor; DROP TABLE users; --",
            "safe@example.com",
            "hash-safe",
            db_path=self.db_path,
        )
        self.assertEqual(user["name"], "O'Connor; DROP TABLE users; --")
        # Table must still exist and hold the row verbatim.
        self.assertIn("users", get_table_names(self.db_path))

        with self.assertRaises(ValueError):
            create_interview_session(user["user_id"], "Behavioral", db_path=self.db_path)
        with self.assertRaises(ValueError):
            create_interview_session(user["user_id"], "HR", status="unknown", db_path=self.db_path)
        with self.assertRaises(ValueError):
            create_interview_session(user["user_id"], "HR", total_score=105, db_path=self.db_path)

    def test_transaction_rollback_and_shared_connection(self) -> None:
        with self.assertRaises(RuntimeError):
            with db_connection(self.db_path) as conn:
                add_user("Temp", "temp@example.com", "hash-temp", conn=conn)
                raise RuntimeError("Simulate failure before commit")

        self.assertIsNone(get_user_by_email("temp@example.com", db_path=self.db_path))

        # Shared connection commits multiple operations atomically.
        with db_connection(self.db_path) as conn:
            u = add_user("Atomic", "atomic@example.com", "hash-at", conn=conn)
            s = create_interview_session(u["user_id"], "HR", conn=conn)
            save_interview_answer(s["session_id"], "Q atomic", "A atomic", conn=conn)

        persisted_user = get_user_by_email("atomic@example.com", db_path=self.db_path)
        self.assertIsNotNone(persisted_user)
        sessions = get_interview_sessions(persisted_user["user_id"], db_path=self.db_path)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(len(get_session_answers(sessions[0]["session_id"], db_path=self.db_path)), 1)

    # ------------------------------------------------------------------
    # Persistence across close & reopen
    # ------------------------------------------------------------------

    def test_data_persists_after_closing_and_reopening_database(self) -> None:
        user = add_user("Persist", "persist@example.com", "hash-persist", db_path=self.db_path)
        session = create_interview_session(user["user_id"], "Technical", db_path=self.db_path)
        answer = save_interview_answer(
            session["session_id"],
            "What is a B-tree index?",
            "A balanced search tree used for fast database lookups.",
            score=92.0,
            feedback="Accurate answer.",
            db_path=self.db_path,
        )
        update_interview_session(
            session["session_id"],
            total_score=92.0,
            feedback_summary="Strong database fundamentals.",
            status="completed",
            db_path=self.db_path,
        )

        # Open a brand-new standalone SQLite connection to simulate app restart.
        reopened = sqlite3.connect(str(self.db_path))
        try:
            reopened.row_factory = sqlite3.Row
            u_row = reopened.execute(
                "SELECT user_id, name, email FROM users WHERE user_id = ?;",
                (user["user_id"],),
            ).fetchone()
            s_row = reopened.execute(
                "SELECT total_score, feedback_summary, status FROM interview_sessions WHERE session_id = ?;",
                (session["session_id"],),
            ).fetchone()
            a_row = reopened.execute(
                "SELECT question, score, feedback FROM interview_answers WHERE answer_id = ?;",
                (answer["answer_id"],),
            ).fetchone()
        finally:
            reopened.close()

        self.assertEqual(u_row["email"], "persist@example.com")
        self.assertEqual(s_row["total_score"], 92.0)
        self.assertEqual(s_row["status"], "completed")
        self.assertEqual(a_row["question"], "What is a B-tree index?")
        self.assertEqual(a_row["score"], 92.0)


if __name__ == "__main__":
    unittest.main()
