"""Authentication business logic built on the existing SQLite database layer.

Reuses ``src.interviewsense.database`` exclusively — never creates a second
database, duplicates user tables, or logs passwords/password hashes.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from src.interviewsense.database import (
    DatabaseError,
    DuplicateEmailError,
    add_user,
    get_user_by_email,
)
from src.interviewsense.database.connection import PathLike

from .passwords import (
    hash_password,
    validate_email,
    validate_full_name,
    validate_password_strength,
    verify_password,
)

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."

# Dummy hash used when email is not found so timing stays closer to real checks.
_DUMMY_HASH = hash_password("DummyTimingGuard9")


@dataclass(frozen=True)
class AuthResult:
    """Result object returned by registration and authentication operations."""

    success: bool
    user: Optional[dict[str, Any]] = None
    message: str = ""


def _strip_sensitive_fields(user: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a user dict guaranteed to exclude ``password_hash``."""
    return {k: v for k, v in user.items() if k != "password_hash"}


def register_user(
    name: str,
    email: str,
    password: str,
    confirm_password: str,
    *,
    db_path: Optional[PathLike] = None,
) -> AuthResult:
    """Validate inputs, hash password, and register a new user account."""
    ok_name, name_err = validate_full_name(name)
    if not ok_name:
        return AuthResult(success=False, message=name_err or "Invalid full name.")

    ok_email, email_err = validate_email(email)
    if not ok_email:
        return AuthResult(success=False, message=email_err or "Invalid email address.")

    ok_pw, pw_err = validate_password_strength(password)
    if not ok_pw:
        return AuthResult(success=False, message=pw_err or "Invalid password.")

    if not isinstance(confirm_password, str) or password != confirm_password:
        return AuthResult(success=False, message="Passwords do not match.")

    clean_name = name.strip()
    clean_email = email.strip().lower()
    password_hash = hash_password(password)

    try:
        user = add_user(clean_name, clean_email, password_hash, db_path=db_path)
    except DuplicateEmailError:
        return AuthResult(
            success=False,
            message="An account with this email address already exists.",
        )
    except (DatabaseError, ValueError):
        logger.error("Registration failed due to a database or validation error.")
        return AuthResult(
            success=False,
            message="Unable to complete registration right now. Please try again.",
        )

    logger.debug("Registered new user account user_id=%s.", user.get("user_id"))
    return AuthResult(
        success=True,
        user=_strip_sensitive_fields(user),
        message="Account created successfully! Please sign in.",
    )


def authenticate_user(
    email: str,
    password: str,
    *,
    db_path: Optional[PathLike] = None,
) -> AuthResult:
    """Verify user credentials against the stored PBKDF2-HMAC-SHA256 hash.

    Always returns a generic error message when credentials are invalid to
    avoid leaking whether an email address is registered.
    """
    ok_email, _ = validate_email(email)
    if not ok_email or not isinstance(password, str) or not password:
        return AuthResult(success=False, message=INVALID_CREDENTIALS_MESSAGE)

    clean_email = email.strip().lower()

    try:
        record = get_user_by_email(
            clean_email, include_password_hash=True, db_path=db_path
        )
    except (DatabaseError, ValueError):
        logger.error("Authentication lookup failed due to a database error.")
        return AuthResult(
            success=False,
            message="Unable to sign in right now. Please try again.",
        )

    if record is None:
        # Spend comparable verification work to reduce user-enumeration timing signal.
        verify_password(password, _DUMMY_HASH)
        return AuthResult(success=False, message=INVALID_CREDENTIALS_MESSAGE)

    stored_hash = record.get("password_hash", "")
    if not verify_password(password, stored_hash):
        return AuthResult(success=False, message=INVALID_CREDENTIALS_MESSAGE)

    public_user = _strip_sensitive_fields(record)
    logger.debug("Authenticated user_id=%s.", public_user.get("user_id"))
    return AuthResult(
        success=True,
        user=public_user,
        message="Login successful.",
    )


def check_record_ownership(
    owner_user_id: Optional[int],
    current_user_id: Optional[int],
) -> bool:
    """Return ``True`` only when both IDs are positive ints and match exactly."""
    if (
        owner_user_id is None
        or current_user_id is None
        or isinstance(owner_user_id, bool)
        or isinstance(current_user_id, bool)
        or not isinstance(owner_user_id, int)
        or not isinstance(current_user_id, int)
    ):
        return False
    return owner_user_id > 0 and owner_user_id == current_user_id


def require_ownership(
    owner_user_id: Optional[int],
    current_user_id: Optional[int],
) -> None:
    """Raise ``PermissionError`` if ``current_user_id`` does not own the record."""
    if not check_record_ownership(owner_user_id, current_user_id):
        raise PermissionError("You do not have permission to access this resource.")
