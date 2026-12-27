"""Secure password hashing and input validation utilities for InterviewSense AI.

Uses Python's standard-library PBKDF2-HMAC-SHA256 with a unique random salt
per password and constant-time digest comparison via ``hmac.compare_digest``.
No custom cryptography or external dependencies are used.

Stored hash format:
    ``pbkdf2_sha256$<iterations>$<salt_b64>$<derived_key_b64>``
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
import secrets
from typing import Optional, Tuple

HASH_ALGORITHM = "pbkdf2_sha256"
PBKDF2_DIGEST = "sha256"
PBKDF2_ITERATIONS = 310_000
SALT_BYTES = 16
DERIVED_KEY_BYTES = 32

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 120

_EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
_MIN_ALLOWED_ITERATIONS = 10_000
_MAX_ALLOWED_ITERATIONS = 5_000_000


def validate_full_name(name: str) -> Tuple[bool, Optional[str]]:
    """Validate a user's full name for registration."""
    if not isinstance(name, str) or not name.strip():
        return False, "Full name is required."
    cleaned = name.strip()
    if len(cleaned) < MIN_NAME_LENGTH:
        return False, f"Full name must be at least {MIN_NAME_LENGTH} characters."
    if len(cleaned) > MAX_NAME_LENGTH:
        return False, f"Full name must not exceed {MAX_NAME_LENGTH} characters."
    return True, None


def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """Validate an email address format."""
    if not isinstance(email, str) or not email.strip():
        return False, "Email address is required."
    cleaned = email.strip().lower()
    if len(cleaned) > 254 or not _EMAIL_PATTERN.match(cleaned):
        return False, "Please enter a valid email address."
    return True, None


def validate_password_strength(plain_password: str) -> Tuple[bool, Optional[str]]:
    """Enforce reasonable baseline password strength requirements."""
    if not isinstance(plain_password, str) or not plain_password:
        return False, "Password is required."
    if len(plain_password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        return False, f"Password must not exceed {MAX_PASSWORD_LENGTH} characters."
    has_letter = any(ch.isalpha() for ch in plain_password)
    has_digit = any(ch.isdigit() for ch in plain_password)
    if not (has_letter and has_digit):
        return False, "Password must contain at least one letter and one number."
    return True, None


def hash_password(plain_password: str, *, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Hash a plain-text password with PBKDF2-HMAC-SHA256 and a random salt.

    Returns an encoded string containing algorithm, iteration count, salt, and
    derived key. Raises ``ValueError`` if inputs are invalid.
    """
    if not isinstance(plain_password, str) or not plain_password:
        raise ValueError("Password must be a non-empty string.")
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must not exceed {MAX_PASSWORD_LENGTH} characters.")
    if (
        isinstance(iterations, bool)
        or not isinstance(iterations, int)
        or iterations < _MIN_ALLOWED_ITERATIONS
        or iterations > _MAX_ALLOWED_ITERATIONS
    ):
        raise ValueError("Invalid PBKDF2 iteration count.")

    salt = secrets.token_bytes(SALT_BYTES)
    derived_key = hashlib.pbkdf2_hmac(
        PBKDF2_DIGEST,
        plain_password.encode("utf-8"),
        salt,
        iterations,
        dklen=DERIVED_KEY_BYTES,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    key_b64 = base64.b64encode(derived_key).decode("ascii")
    return f"{HASH_ALGORITHM}${iterations}${salt_b64}${key_b64}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plain-text password against an encoded PBKDF2-HMAC-SHA256 hash.

    Uses constant-time comparison and returns ``False`` safely for invalid,
    empty, or malformed stored hashes.
    """
    if not isinstance(plain_password, str) or not plain_password:
        return False
    if len(plain_password) > MAX_PASSWORD_LENGTH:
        return False
    if not isinstance(stored_hash, str) or not stored_hash:
        return False

    parts = stored_hash.split("$")
    if len(parts) != 4:
        return False

    algorithm, iterations_str, salt_b64, expected_b64 = parts
    if algorithm != HASH_ALGORITHM:
        return False

    try:
        iterations = int(iterations_str)
    except ValueError:
        return False
    if iterations < _MIN_ALLOWED_ITERATIONS or iterations > _MAX_ALLOWED_ITERATIONS:
        return False

    try:
        salt = base64.b64decode(salt_b64.encode("ascii"), validate=True)
        expected_key = base64.b64decode(expected_b64.encode("ascii"), validate=True)
    except (binascii.Error, ValueError, UnicodeEncodeError):
        return False

    if not salt or not expected_key:
        return False

    try:
        candidate_key = hashlib.pbkdf2_hmac(
            PBKDF2_DIGEST,
            plain_password.encode("utf-8"),
            salt,
            iterations,
            dklen=len(expected_key),
        )
    except (ValueError, TypeError):
        return False

    return hmac.compare_digest(candidate_key, expected_key)
