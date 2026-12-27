# InterviewSense AI — SQLite Database Foundation (Phase 2)

This document describes the reusable SQLite persistence layer added under `src/interviewsense/database/`.

> **Scope note:** Phase 2 provides only the database foundation. Authentication, login UI, HR/Technical interview integration, and progress dashboards belong to later phases.

---

## Module Layout

```text
src/interviewsense/database/
├── __init__.py       # Public re-exports for the database API
├── connection.py     # Path config, PRAGMAs, connection/transaction helpers, exceptions
├── schema.py         # Idempotent DDL (tables, constraints, indexes), schema helpers
└── operations.py     # Parameterised CRUD operations with validation & ownership checks
```

Uses Python's built-in `sqlite3` module — no extra packages are required.

---

## Database Location & Configuration

- **Default path:** `data/interviewsense.db` (relative to the project root)
- **Override via environment variable:** `INTERVIEWSENSE_DB_PATH`
- **Override per call:** pass `db_path=...` to any database function

Parent directories and the SQLite file are created automatically on first use. Calling `initialize_database()` repeatedly is safe and never deletes or overwrites existing records.

---

## Schema & Relationships

```text
users (1) ────────< (N) interview_sessions (1) ────────< (N) interview_answers
```

### `users`
| Column | Type | Constraints |
|---|---|---|
| `user_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `name` | `TEXT` | `NOT NULL`, non-empty |
| `email` | `TEXT` | `NOT NULL`, `UNIQUE COLLATE NOCASE`, non-empty |
| `password_hash` | `TEXT` | `NOT NULL`, non-empty (store hashes only) |
| `created_at` | `TEXT` | `NOT NULL`, ISO-8601 UTC default |
| `updated_at` | `TEXT` | `NOT NULL`, ISO-8601 UTC default |

### `interview_sessions`
| Column | Type | Constraints |
|---|---|---|
| `session_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `user_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY -> users(user_id) ON DELETE CASCADE` |
| `interview_type` | `TEXT` | `NOT NULL`, `CHECK (interview_type IN ('HR', 'Technical'))` |
| `interview_date` | `TEXT` | `NOT NULL`, ISO-8601 UTC default |
| `total_score` | `REAL` | Nullable, `CHECK (0 <= total_score <= 100)` |
| `feedback_summary` | `TEXT` | Nullable |
| `status` | `TEXT` | `NOT NULL`, default `'in_progress'`, `CHECK ('in_progress', 'completed', 'cancelled')` |
| `created_at` | `TEXT` | `NOT NULL`, ISO-8601 UTC default |
| `run_id` | `TEXT` | Nullable, unique per `(user_id, interview_type)` when non-NULL (persistent idempotency) |

### `interview_answers`
| Column | Type | Constraints |
|---|---|---|
| `answer_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `session_id` | `INTEGER` | `NOT NULL`, `FOREIGN KEY -> interview_sessions(session_id) ON DELETE CASCADE` |
| `question` | `TEXT` | `NOT NULL`, non-empty |
| `submitted_answer` | `TEXT` | Nullable |
| `score` | `REAL` | Nullable, `CHECK (0 <= score <= 100)` |
| `feedback` | `TEXT` | Nullable |
| `created_at` | `TEXT` | `NOT NULL`, ISO-8601 UTC default |

### Indexes
- Automatic unique index on `users(email)` (`UNIQUE COLLATE NOCASE`)
- `idx_interview_sessions_user_id` on `interview_sessions(user_id)`
- `idx_interview_sessions_user_date` on `interview_sessions(user_id, interview_date DESC)`
- `idx_interview_sessions_type` on `interview_sessions(interview_type)`
- `idx_interview_sessions_user_type_run_id` **UNIQUE** on `interview_sessions(user_id, interview_type, run_id) WHERE run_id IS NOT NULL`
- `idx_interview_answers_session_id` on `interview_answers(session_id)`

---

## Usage Examples

```python
from src.interviewsense.database import (
    initialize_database,
    db_connection,
    add_user,
    get_user_by_email,
    get_user_by_id,
    update_user,
    create_interview_session,
    get_interview_sessions,
    update_interview_session,
    save_interview_answer,
    get_session_answers,
    update_interview_answer,
)

# 1. Initialise the database (safe to run on every startup)
initialize_database()

# 2. Create and look up a user (always pass a password HASH, never plain text)
user = add_user("Alice Smith", "alice@example.com", "<secure-password-hash>")
same_user = get_user_by_email("alice@example.com")          # excludes password_hash
by_id = get_user_by_id(user["user_id"])
update_user(user["user_id"], name="Alice Johnson")

# 3. Create a session and save answers atomically in one transaction
with db_connection() as conn:
    session = create_interview_session(user["user_id"], "Technical", conn=conn)
    answer = save_interview_answer(
        session["session_id"],
        "Explain database indexing.",
        "Indexes speed up lookups using structures like B-trees.",
        user_id=user["user_id"],
        conn=conn,
    )
    update_interview_answer(
        answer["answer_id"],
        user_id=user["user_id"],
        score=88.0,
        feedback="Clear explanation.",
        conn=conn,
    )
    update_interview_session(
        session["session_id"],
        user_id=user["user_id"],
        total_score=88.0,
        feedback_summary="Solid fundamentals.",
        status="completed",
        conn=conn,
    )

# 4. Read interview history and answers
history = get_interview_sessions(user["user_id"], interview_type="Technical")
answers = get_session_answers(session["session_id"], user_id=user["user_id"])
```

---

## Security & Integrity Notes

- **Parameterised SQL only:** All queries use `?` placeholders; user values are never concatenated into SQL strings.
- **No plain-text passwords:** Callers must hash passwords before passing `password_hash`. `password_hash` is never logged and is excluded from returned dicts unless `include_password_hash=True` is explicitly passed.
- **Foreign keys enforced:** `PRAGMA foreign_keys = ON;` is executed on every opened connection.
- **Ownership guards:** Passing `user_id` to session/answer reads, inserts, and updates prevents accessing or modifying another user's records.
- **Transaction safety:** `db_connection()` commits on success, rolls back on exception, and always closes the connection. Pass `conn=` to share a single connection/transaction across multiple calls.

---

## Running the Database Tests

```powershell
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m unittest tests/test_database.py -v
```
