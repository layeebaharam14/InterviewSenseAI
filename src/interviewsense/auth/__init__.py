"""InterviewSense AI authentication package (Phase 3)."""

from .passwords import (
    HASH_ALGORITHM,
    MAX_NAME_LENGTH,
    MAX_PASSWORD_LENGTH,
    MIN_NAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    PBKDF2_ITERATIONS,
    hash_password,
    validate_email,
    validate_full_name,
    validate_password_strength,
    verify_password,
)
from .service import (
    INVALID_CREDENTIALS_MESSAGE,
    AuthResult,
    authenticate_user,
    check_record_ownership,
    register_user,
    require_ownership,
)
from .session import (
    AUTH_QUERY_PARAM,
    PUBLIC_PAGES,
    clear_all_server_sessions,
    enforce_authentication,
    get_current_user,
    get_current_user_id,
    init_auth_state,
    is_authenticated,
    is_protected_page,
    login_user_session,
    logout_user_session,
    verify_session_ownership,
)

__all__ = [
    # Passwords & validation
    "HASH_ALGORITHM",
    "PBKDF2_ITERATIONS",
    "MIN_PASSWORD_LENGTH",
    "MAX_PASSWORD_LENGTH",
    "MIN_NAME_LENGTH",
    "MAX_NAME_LENGTH",
    "hash_password",
    "verify_password",
    "validate_full_name",
    "validate_email",
    "validate_password_strength",
    # Auth service
    "INVALID_CREDENTIALS_MESSAGE",
    "AuthResult",
    "register_user",
    "authenticate_user",
    "check_record_ownership",
    "require_ownership",
    # Session management
    "PUBLIC_PAGES",
    "AUTH_QUERY_PARAM",
    "init_auth_state",
    "is_authenticated",
    "get_current_user",
    "get_current_user_id",
    "login_user_session",
    "logout_user_session",
    "is_protected_page",
    "enforce_authentication",
    "verify_session_ownership",
    "clear_all_server_sessions",
]
