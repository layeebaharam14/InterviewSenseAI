"""Streamlit authentication session management for InterviewSense AI.

Design:
- Keeps only public user metadata (``user_id``, ``name``, ``email``, timestamps)
  and an opaque random 256-bit session token in ``st.session_state`` — never
  plain-text passwords or password hashes.
- Registers the opaque token server-side mapped to ``(user_id, resolved_db_path)``
  so browser refreshes can safely restore an active authenticated session
  without putting any guessable user ID in the URL or trusting client inputs.
- Invalidates the server-side token and clears all authentication and interview
  session state on logout so no data can leak across user accounts.
"""

from __future__ import annotations

import logging
import secrets
import threading
from typing import Any, Optional, Tuple

import streamlit as st

from src.interviewsense.database import (
    DatabaseError,
    get_user_by_id,
    resolve_db_path,
)
from src.interviewsense.database.connection import PathLike

from .service import check_record_ownership

logger = logging.getLogger(__name__)

PUBLIC_PAGES = frozenset({"splash", "public_landing", "login", "register"})
AUTH_QUERY_PARAM = "auth_session"

AUTH_STATE_KEYS = (
    "auth_authenticated",
    "auth_user_id",
    "auth_user",
    "auth_token",
    "auth_flash_success",
    "auth_db_path",
)

# Interview/transient session keys cleared on logout to prevent cross-account leakage.
_INTERVIEW_RESET_KEYS = (
    "current_questions",
    "question_index",
    "video_results",
    "audio_results",
    "question_spoken",
    "is_recording",
    "frames",
    "analysis_done",
    "hardware_verified",
    "_hr_perm_state",
    "_hr_perm_attempt",
    "_hr_perm_message",
    "_hr_perm_verified_once",
    "_technical_perm_state",
    "_technical_perm_attempt",
    "_technical_perm_message",
    "_technical_perm_verified_once",
    "last_audio_error",
    "candidate_name",
    "hr_run_id",
    "hr_saved_session_id",
    "technical_saved_session_id",
    "technical_domain",
    "technical_skills",
    "technical_difficulty",
    "technical_num_questions",
    "previous_technical_domain",
    "technical_questions",
    "technical_question_index",
    "technical_interview_stage",
    "technical_recording_start_time",
    "technical_frames",
    "technical_video_results",
    "technical_audio_results",
    "technical_overall_visual_analysis",
    "technical_hardware_verified",
    "technical_session_id",
    "technical_audio_files",
    "technical_transcripts",
    "technical_raw_transcripts",
    "technical_answers",
    "technical_interview_completed",
    "technical_interview_submitted",
    "confirm_end_technical",
    "confirm_submit_technical",
    "technical_evaluation_results",
    "technical_overall_score",
    "technical_performance_level",
    "technical_evaluation_completed",
    "technical_question_source",
    "technical_question_model",
    "technical_generation_error",
    "technical_generation_notice",
)

_SESSION_LOCK = threading.RLock()
_ACTIVE_SESSIONS: dict[str, Tuple[int, str]] = {}


def _strip_sensitive_fields(user: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in user.items() if k != "password_hash"}


def _safe_get_query_param(name: str) -> Optional[str]:
    try:
        value = st.query_params.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
        return None
    except Exception:
        return None


def _safe_set_query_param(name: str, value: str) -> None:
    try:
        st.query_params[name] = value
    except Exception:
        pass


def _safe_delete_query_param(name: str) -> None:
    try:
        if name in st.query_params:
            del st.query_params[name]
    except Exception:
        pass


def _register_server_token(user_id: int, db_key: str) -> str:
    token = secrets.token_urlsafe(32)
    with _SESSION_LOCK:
        _ACTIVE_SESSIONS[token] = (user_id, db_key)
    return token


def _lookup_server_token(token: str, db_key: str) -> Optional[int]:
    with _SESSION_LOCK:
        entry = _ACTIVE_SESSIONS.get(token)
    if entry is None:
        return None
    stored_user_id, stored_db_key = entry
    if stored_db_key != db_key:
        return None
    return stored_user_id


def _revoke_server_token(token: Optional[str]) -> None:
    if not token:
        return
    with _SESSION_LOCK:
        _ACTIVE_SESSIONS.pop(token, None)


def clear_all_server_sessions() -> None:
    """Clear the in-memory server session token registry (intended for tests)."""
    with _SESSION_LOCK:
        _ACTIVE_SESSIONS.clear()


def init_auth_state() -> None:
    """Ensure authentication keys exist in ``st.session_state``."""
    if "auth_authenticated" not in st.session_state:
        st.session_state.auth_authenticated = False
    if "auth_user_id" not in st.session_state:
        st.session_state.auth_user_id = None
    if "auth_user" not in st.session_state:
        st.session_state.auth_user = None
    if "auth_token" not in st.session_state:
        st.session_state.auth_token = None
    if "auth_flash_success" not in st.session_state:
        st.session_state.auth_flash_success = None
    if "auth_db_path" not in st.session_state:
        st.session_state.auth_db_path = None


def _restore_session_from_token(*, db_path: Optional[PathLike] = None) -> bool:
    """Restore an active authenticated session after browser refresh if valid."""
    init_auth_state()
    token = st.session_state.get("auth_token") or _safe_get_query_param(AUTH_QUERY_PARAM)
    if not token:
        return False

    db_key = str(resolve_db_path(db_path))
    user_id = _lookup_server_token(token, db_key)
    if user_id is None:
        _safe_delete_query_param(AUTH_QUERY_PARAM)
        return False

    try:
        user = get_user_by_id(user_id, include_password_hash=False, db_path=db_path)
    except (DatabaseError, ValueError):
        logger.error("Failed to verify session user from database.")
        return False

    if user is None:
        _revoke_server_token(token)
        _safe_delete_query_param(AUTH_QUERY_PARAM)
        return False

    safe_user = _strip_sensitive_fields(user)
    st.session_state.auth_authenticated = True
    st.session_state.auth_user_id = safe_user["user_id"]
    st.session_state.auth_user = safe_user
    st.session_state.auth_token = token
    st.session_state.auth_db_path = db_key
    return True


def is_authenticated(*, db_path: Optional[PathLike] = None) -> bool:
    """Return ``True`` when the current Streamlit session is validly authenticated."""
    init_auth_state()
    db_key = str(resolve_db_path(db_path))

    if (
        st.session_state.get("auth_authenticated") is True
        and isinstance(st.session_state.get("auth_user_id"), int)
        and isinstance(st.session_state.get("auth_user"), dict)
    ):
        stored_db = st.session_state.get("auth_db_path")
        token = st.session_state.get("auth_token")
        # Confirm DB binding and active server token match.
        if stored_db == db_key and (
            token is None or _lookup_server_token(token, db_key) == st.session_state.get("auth_user_id")
        ):
            return True
        return False

    # Attempt safe restoration after a full browser reload using opaque server token.
    return _restore_session_from_token(db_path=db_path)


def get_current_user(*, db_path: Optional[PathLike] = None) -> Optional[dict[str, Any]]:
    """Return the safe profile dict of the currently authenticated user, or ``None``."""
    if not is_authenticated(db_path=db_path):
        return None
    user = st.session_state.get("auth_user")
    return _strip_sensitive_fields(user) if isinstance(user, dict) else None


def get_current_user_id(*, db_path: Optional[PathLike] = None) -> Optional[int]:
    """Return the authenticated user's database ``user_id``, or ``None``."""
    user = get_current_user(db_path=db_path)
    if user is None:
        return None
    uid = user.get("user_id")
    return uid if isinstance(uid, int) and not isinstance(uid, bool) and uid > 0 else None


def login_user_session(user: dict[str, Any], *, db_path: Optional[PathLike] = None) -> None:
    """Establish an authenticated session for ``user`` (without storing passwords).

    If another user was previously authenticated in this Streamlit session,
    their session token and transient interview state are cleared first.
    """
    init_auth_state()
    if not isinstance(user, dict) or not isinstance(user.get("user_id"), int):
        raise ValueError("A valid user record with an integer user_id is required.")

    old_token = st.session_state.get("auth_token")
    old_user_id = st.session_state.get("auth_user_id")
    if old_token:
        _revoke_server_token(old_token)
    if old_user_id is not None and old_user_id != user["user_id"]:
        for key in _INTERVIEW_RESET_KEYS:
            if key in st.session_state:
                del st.session_state[key]

    safe_user = _strip_sensitive_fields(user)
    db_key = str(resolve_db_path(db_path))
    token = _register_server_token(safe_user["user_id"], db_key)

    st.session_state.auth_authenticated = True
    st.session_state.auth_user_id = safe_user["user_id"]
    st.session_state.auth_user = safe_user
    st.session_state.auth_token = token
    st.session_state.auth_db_path = db_key
    st.session_state.auth_flash_success = None
    _safe_set_query_param(AUTH_QUERY_PARAM, token)
    logger.debug("Established authenticated session for user_id=%s.", safe_user["user_id"])


def logout_user_session() -> None:
    """Log out the current user, invalidate their session token, and clear state."""
    init_auth_state()
    token = st.session_state.get("auth_token") or _safe_get_query_param(AUTH_QUERY_PARAM)
    _revoke_server_token(token)
    _safe_delete_query_param(AUTH_QUERY_PARAM)

    st.session_state.auth_authenticated = False
    st.session_state.auth_user_id = None
    st.session_state.auth_user = None
    st.session_state.auth_token = None
    st.session_state.auth_db_path = None
    st.session_state.auth_flash_success = None

    for key in _INTERVIEW_RESET_KEYS:
        if key in st.session_state:
            del st.session_state[key]

    st.session_state.splash_shown = True
    st.session_state.current_page = "public_landing"
    st.session_state.public_tab = "Home"
    st.session_state.current_tab = "Home"
    logger.debug("Cleared authenticated session and reset to public landing page.")


def is_protected_page(page: Optional[str]) -> bool:
    """Return ``True`` if ``page`` requires an authenticated user session."""
    return page not in PUBLIC_PAGES


def enforce_authentication(page: Optional[str], *, db_path: Optional[PathLike] = None) -> str:
    """Gate protected pages behind authentication.

    Returns ``'login'`` when an unauthenticated user attempts to access any
    protected page; otherwise returns the requested page unchanged.
    """
    init_auth_state()
    authed = is_authenticated(db_path=db_path)

    if not authed and is_protected_page(page):
        st.session_state.current_page = "login"
        return "login"

    if not page:
        target = "landing" if authed else "login"
        st.session_state.current_page = target
        return target

    return page


def verify_session_ownership(
    resource_user_id: Optional[int],
    *,
    db_path: Optional[PathLike] = None,
) -> bool:
    """Check whether the currently authenticated user owns ``resource_user_id``."""
    return check_record_ownership(resource_user_id, get_current_user_id(db_path=db_path))
