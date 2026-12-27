"""Unit and integration tests for InterviewSense AI Phase 3 – Authentication.

All tests run against isolated temporary SQLite databases via
``tempfile.TemporaryDirectory`` and ``INTERVIEWSENSE_DB_PATH`` so the real
project database is never modified.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Ensure project root is importable regardless of working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streamlit.testing.v1 import AppTest

from src.interviewsense.auth import (
    AUTH_QUERY_PARAM,
    HASH_ALGORITHM,
    INVALID_CREDENTIALS_MESSAGE,
    authenticate_user,
    check_record_ownership,
    clear_all_server_sessions,
    enforce_authentication,
    get_current_user,
    get_current_user_id,
    hash_password,
    init_auth_state,
    is_authenticated,
    login_user_session,
    logout_user_session,
    register_user,
    require_ownership,
    verify_password,
    verify_session_ownership,
)
from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    get_user_by_email,
    initialize_database,
)


class _FakeSessionState(dict):
    """Minimal dict supporting attribute access like Streamlit's SessionState."""

    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    def __setattr__(self, key, value):
        self[key] = value

    def __delattr__(self, item):
        try:
            del self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc


class TestPasswordHashing(unittest.TestCase):
    """Tests for PBKDF2-HMAC-SHA256 hashing and verification."""

    def test_1_password_hashing_format_and_no_plaintext(self) -> None:
        plain = "Str0ngPass!23"
        encoded = hash_password(plain)
        self.assertIsInstance(encoded, str)
        self.assertNotIn(plain, encoded)
        parts = encoded.split("$")
        self.assertEqual(len(parts), 4)
        self.assertEqual(parts[0], HASH_ALGORITHM)
        self.assertTrue(parts[1].isdigit())
        self.assertTrue(len(parts[2]) > 0)
        self.assertTrue(len(parts[3]) > 0)

    def test_2_unique_salt_generation(self) -> None:
        hash_a = hash_password("SamePassword123")
        hash_b = hash_password("SamePassword123")
        self.assertNotEqual(hash_a, hash_b)
        self.assertNotEqual(hash_a.split("$")[2], hash_b.split("$")[2])

    def test_3_correct_password_verification(self) -> None:
        plain = "VerifyMe2026!"
        stored = hash_password(plain)
        self.assertTrue(verify_password(plain, stored))

    def test_4_incorrect_password_and_malformed_hash_rejection(self) -> None:
        stored = hash_password("CorrectPass1")
        self.assertFalse(verify_password("WrongPass1", stored))
        self.assertFalse(verify_password("", stored))
        self.assertFalse(verify_password("CorrectPass1", "CorrectPass1"))
        self.assertFalse(verify_password("CorrectPass1", ""))
        self.assertFalse(verify_password("CorrectPass1", "sha256$bad$salt$hash"))
        self.assertFalse(verify_password("CorrectPass1", "pbkdf2_sha256$notint$aa$bb"))
        self.assertFalse(verify_password("CorrectPass1", "pbkdf2_sha256$10$aa$bb"))
        self.assertFalse(verify_password("CorrectPass1", "pbkdf2_sha256$310000$%%%$%%%"))


class TestAuthService(unittest.TestCase):
    """Tests for user registration, login, and validation against temporary SQLite DB."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "auth_test.db"
        initialize_database(self.db_path)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def test_5_registration_with_valid_details(self) -> None:
        with self.assertLogs("src.interviewsense.auth", level=logging.DEBUG) as logs:
            result = register_user(
                "Alice Smith",
                "Alice.Smith@Example.com",
                "SecurePass99",
                "SecurePass99",
                db_path=self.db_path,
            )
        self.assertTrue(result.success)
        self.assertIsNotNone(result.user)
        self.assertEqual(result.user["name"], "Alice Smith")
        self.assertEqual(result.user["email"], "alice.smith@example.com")
        self.assertNotIn("password_hash", result.user)

        stored = get_user_by_email(
            "alice.smith@example.com", include_password_hash=True, db_path=self.db_path
        )
        self.assertIsNotNone(stored)
        self.assertNotEqual(stored["password_hash"], "SecurePass99")
        self.assertTrue(verify_password("SecurePass99", stored["password_hash"]))

        # Neither plain password nor hash may appear in logs.
        combined_logs = "\n".join(logs.output)
        self.assertNotIn("SecurePass99", combined_logs)
        self.assertNotIn(stored["password_hash"], combined_logs)

    def test_6_duplicate_email_rejection(self) -> None:
        first = register_user(
            "Alice One", "alice@example.com", "Password1A", "Password1A", db_path=self.db_path
        )
        self.assertTrue(first.success)

        dup = register_user(
            "Alice Two", "ALICE@EXAMPLE.COM", "Password2B", "Password2B", db_path=self.db_path
        )
        self.assertFalse(dup.success)
        self.assertIn("already exists", dup.message.lower())

    def test_7_invalid_email_rejection(self) -> None:
        for bad_email in ("", "not-an-email", "missing@domain", "@example.com", "a b@c.com"):
            res = register_user(
                "Valid Name", bad_email, "Password123", "Password123", db_path=self.db_path
            )
            self.assertFalse(res.success, msg=f"Expected rejection for email={bad_email!r}")

    def test_8_password_mismatch_and_weak_password_handling(self) -> None:
        mismatch = register_user(
            "Bob Lee", "bob@example.com", "Password123", "Password456", db_path=self.db_path
        )
        self.assertFalse(mismatch.success)
        self.assertIn("match", mismatch.message.lower())

        short_pw = register_user(
            "Bob Lee", "bob@example.com", "Ab1", "Ab1", db_path=self.db_path
        )
        self.assertFalse(short_pw.success)

        no_digit = register_user(
            "Bob Lee", "bob@example.com", "OnlyLetters", "OnlyLetters", db_path=self.db_path
        )
        self.assertFalse(no_digit.success)

    def test_9_successful_login(self) -> None:
        register_user(
            "Carol Test", "carol@example.com", "StrongPw2026", "StrongPw2026", db_path=self.db_path
        )
        result = authenticate_user("CAROL@example.com", "StrongPw2026", db_path=self.db_path)
        self.assertTrue(result.success)
        self.assertIsNotNone(result.user)
        self.assertEqual(result.user["email"], "carol@example.com")
        self.assertNotIn("password_hash", result.user)

    def test_10_failed_login_uses_generic_message(self) -> None:
        register_user(
            "Dave Test", "dave@example.com", "StrongPw2026", "StrongPw2026", db_path=self.db_path
        )
        wrong_pw = authenticate_user("dave@example.com", "WrongPw2026", db_path=self.db_path)
        unknown_email = authenticate_user("nobody@example.com", "StrongPw2026", db_path=self.db_path)

        self.assertFalse(wrong_pw.success)
        self.assertFalse(unknown_email.success)
        self.assertEqual(wrong_pw.message, INVALID_CREDENTIALS_MESSAGE)
        self.assertEqual(unknown_email.message, INVALID_CREDENTIALS_MESSAGE)


class TestSessionManagementAndIsolation(unittest.TestCase):
    """Tests for session state, refresh token restoration, logout, and isolation."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "session_test.db"
        initialize_database(self.db_path)

        self.fake_state = _FakeSessionState()
        self.fake_query_params: dict[str, str] = {}

        self._state_patcher = mock.patch(
            "src.interviewsense.auth.session.st.session_state", self.fake_state
        )
        self._qp_patcher = mock.patch(
            "src.interviewsense.auth.session.st.query_params", self.fake_query_params
        )
        self._state_patcher.start()
        self._qp_patcher.start()

        init_auth_state()
        self.user_a = register_user(
            "User Alpha", "alpha@example.com", "AlphaPass1", "AlphaPass1", db_path=self.db_path
        ).user
        self.user_b = register_user(
            "User Beta", "beta@example.com", "BetaPass2", "BetaPass2", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        self._qp_patcher.stop()
        self._state_patcher.stop()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def test_11_authenticated_session_and_browser_refresh_restore(self) -> None:
        self.assertFalse(is_authenticated(db_path=self.db_path))
        self.assertIsNone(get_current_user(db_path=self.db_path))

        login_user_session(self.user_a, db_path=self.db_path)
        self.assertTrue(is_authenticated(db_path=self.db_path))
        self.assertEqual(get_current_user_id(db_path=self.db_path), self.user_a["user_id"])
        self.assertNotIn("password", self.fake_state["auth_user"])
        self.assertNotIn("password_hash", self.fake_state["auth_user"])

        # Opaque token placed in query params must NOT expose numeric user_id or email.
        token = self.fake_query_params.get(AUTH_QUERY_PARAM)
        self.assertIsNotNone(token)
        self.assertNotIn("alpha@example.com", token)
        self.assertTrue(len(token) >= 32)

        # Simulate a browser refresh: empty session_state, query_params retained.
        self.fake_state.clear()
        self.assertTrue(is_authenticated(db_path=self.db_path))
        self.assertEqual(get_current_user_id(db_path=self.db_path), self.user_a["user_id"])

    def test_12_logout_clears_session_and_invalidates_token(self) -> None:
        login_user_session(self.user_a, db_path=self.db_path)
        old_token = self.fake_query_params[AUTH_QUERY_PARAM]
        self.fake_state["candidate_name"] = "User Alpha"
        self.fake_state["current_questions"] = ["Tell me about yourself"]

        logout_user_session()
        self.assertFalse(is_authenticated(db_path=self.db_path))
        self.assertIsNone(get_current_user_id(db_path=self.db_path))
        self.assertEqual(self.fake_state["current_page"], "public_landing")
        self.assertTrue(self.fake_state["splash_shown"])
        self.assertNotIn(AUTH_QUERY_PARAM, self.fake_query_params)
        self.assertNotIn("candidate_name", self.fake_state)
        self.assertNotIn("current_questions", self.fake_state)

        # Replaying the invalidated token after logout must fail.
        self.fake_query_params[AUTH_QUERY_PARAM] = old_token
        self.assertFalse(is_authenticated(db_path=self.db_path))

    def test_13_unauthenticated_access_protection(self) -> None:
        protected_pages = (
            "landing",
            "mode_selection",
            "technical_setup",
            "technical_interview",
            "technical_submission",
            "technical_results",
            "interview",
            "results",
        )
        for page in protected_pages:
            resolved = enforce_authentication(page, db_path=self.db_path)
            self.assertEqual(resolved, "login", msg=f"Protected page {page!r} was not gated!")
            self.assertEqual(self.fake_state["current_page"], "login")

        self.assertEqual(enforce_authentication("register", db_path=self.db_path), "register")
        self.assertEqual(enforce_authentication("login", db_path=self.db_path), "login")

    def test_14_user_account_isolation(self) -> None:
        self.assertFalse(check_record_ownership(self.user_a["user_id"], None))
        self.assertFalse(check_record_ownership(self.user_a["user_id"], self.user_b["user_id"]))
        self.assertTrue(check_record_ownership(self.user_a["user_id"], self.user_a["user_id"]))

        with self.assertRaises(PermissionError):
            require_ownership(self.user_a["user_id"], self.user_b["user_id"])

        login_user_session(self.user_a, db_path=self.db_path)
        self.fake_state["technical_domain"] = "DBMS"
        self.assertTrue(verify_session_ownership(self.user_a["user_id"], db_path=self.db_path))
        self.assertFalse(verify_session_ownership(self.user_b["user_id"], db_path=self.db_path))

        # Switching directly to User B must clear User A's transient interview state.
        login_user_session(self.user_b, db_path=self.db_path)
        self.assertEqual(get_current_user_id(db_path=self.db_path), self.user_b["user_id"])
        self.assertNotIn("technical_domain", self.fake_state)
        self.assertFalse(verify_session_ownership(self.user_a["user_id"], db_path=self.db_path))
        self.assertTrue(verify_session_ownership(self.user_b["user_id"], db_path=self.db_path))


class TestStreamlitAuthIntegration(unittest.TestCase):
    """End-to-end AppTest verifying login/register UI, gating, and logout in app.py."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "app_auth_test.db"
        self._env_patcher = mock.patch.dict(
            os.environ, {DB_PATH_ENV_VAR: str(self.db_path)}
        )
        self._env_patcher.start()

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def test_unauthenticated_visitor_blocked_from_protected_pages(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["current_page"] = "mode_selection"
        at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")
        button_labels = [btn.label for btn in at.button]
        self.assertIn("Log In", button_labels)
        self.assertNotIn("Start Interview", button_labels)

    def test_register_login_access_and_logout_flow(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "login"
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

        # Navigate to Register page
        at.button(key="goto_register_button").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "register")

        # Submit valid registration -> auto-login straight to private Home
        at.text_input(key="register_name_input").set_value("Integration User")
        at.text_input(key="register_email_input").set_value("integration@example.com")
        at.text_input(key="register_password_input").set_value("ValidPass2026")
        at.text_input(key="register_confirm_password_input").set_value("ValidPass2026")
        next(btn for btn in at.button if btn.label == "Register").click().run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")
        self.assertTrue(at.session_state["auth_authenticated"])
        self.assertIn("Start Practising →", [btn.label for btn in at.button])

        # Logout returns visitor to public_landing (NOT login)
        at.button(key="auth_logout_button").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertFalse(at.session_state["auth_authenticated"])
        self.assertIsNone(at.session_state["auth_user_id"])

        # Click Let's Get Started -> log back in with the registered account
        at.button(key="btn_pub_header_cta").click().run()
        self.assertEqual(at.session_state["current_page"], "login")
        at.text_input(key="login_email_input").set_value("integration@example.com")
        at.text_input(key="login_password_input").set_value("ValidPass2026")
        next(btn for btn in at.button if btn.label == "Log In").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")
        self.assertTrue(at.session_state["auth_authenticated"])


if __name__ == "__main__":
    unittest.main()
