"""InterviewSense AI SQLite database foundation package."""

from .connection import (
    DB_PATH_ENV_VAR,
    DEFAULT_DB_PATH,
    DatabaseError,
    DuplicateEmailError,
    DuplicateRunError,
    RecordNotFoundError,
    db_connection,
    get_connection,
    get_default_db_path,
    resolve_db_path,
)
from .operations import (
    VALID_INTERVIEW_TYPES,
    VALID_SESSION_STATUSES,
    add_user,
    create_interview_session,
    get_interview_session_by_id,
    get_interview_session_by_run_id,
    get_interview_sessions,
    get_session_answers,
    get_user_by_email,
    get_user_by_id,
    save_interview_answer,
    update_interview_answer,
    update_interview_session,
    update_user,
)
from .schema import (
    SCHEMA_TABLES,
    SCHEMA_VERSION,
    get_index_names,
    get_table_columns,
    get_table_names,
    initialize_database,
)

__all__ = [
    # Connection & config
    "DB_PATH_ENV_VAR",
    "DEFAULT_DB_PATH",
    "DatabaseError",
    "DuplicateEmailError",
    "DuplicateRunError",
    "RecordNotFoundError",
    "get_default_db_path",
    "resolve_db_path",
    "get_connection",
    "db_connection",
    # Schema & initialization
    "SCHEMA_VERSION",
    "SCHEMA_TABLES",
    "initialize_database",
    "get_table_names",
    "get_index_names",
    "get_table_columns",
    # CRUD operations
    "VALID_INTERVIEW_TYPES",
    "VALID_SESSION_STATUSES",
    "add_user",
    "get_user_by_id",
    "get_user_by_email",
    "update_user",
    "create_interview_session",
    "get_interview_session_by_id",
    "get_interview_session_by_run_id",
    "get_interview_sessions",
    "update_interview_session",
    "save_interview_answer",
    "get_session_answers",
    "update_interview_answer",
]
