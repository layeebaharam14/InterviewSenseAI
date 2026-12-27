"""Tests for the reusable authenticated Profile Dropdown menu."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streamlit.testing.v1 import AppTest

from src.interviewsense.auth import clear_all_server_sessions, register_user
from src.interviewsense.database import DB_PATH_ENV_VAR, initialize_database
from src.interviewsense.ui.profile_menu import format_member_since


class TestProfileDropdown(unittest.TestCase):
    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "profile_menu.db"
        self._env_patcher = mock.patch.dict(os.environ, {DB_PATH_ENV_VAR: str(self.db_path)})
        self._env_patcher.start()
        initialize_database(self.db_path)

        self.alice = register_user(
            "Alice Mercer", "alice.menu@example.com", "AlicePass1", "AlicePass1", db_path=self.db_path
        ).user
        self.bob = register_user(
            "Bob Carter", "bob.menu@example.com", "BobPass2", "BobPass2", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def _login(self, email: str, password: str) -> AppTest:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["current_page"] = "login"
        at.run()
        at.text_input(key="login_email_input").set_value(email)
        at.text_input(key="login_password_input").set_value(password)
        next(b for b in at.button if b.label == "Log In").click().run()
        return at

    def test_format_member_since_handles_formats_and_missing(self) -> None:
        self.assertEqual(format_member_since("2026-12-20 09:15:30"), "Dec 20, 2026")
        self.assertEqual(format_member_since("2026-12-20T09:15:30Z"), "Dec 20, 2026")
        self.assertEqual(format_member_since("2026-12-20"), "Dec 20, 2026")
        self.assertEqual(format_member_since(None), "Unavailable")
        self.assertEqual(format_member_since(""), "Unavailable")

    def test_profile_dropdown_shows_user_data_navigates_and_logs_out(self) -> None:
        at = self._login("alice.menu@example.com", "AlicePass1")
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")

        md = " ".join(m.value for m in at.markdown)
        expected_date = format_member_since(self.alice["created_at"])

        # Real authenticated user info inside dropdown (never Bob's)
        self.assertIn("Alice Mercer", md)
        self.assertIn("alice.menu@example.com", md)
        self.assertIn(expected_date, md)
        self.assertIn("Account Information", md)
        self.assertIn("Active", md)
        self.assertNotIn("bob.menu@example.com", md)

        # Quick access button navigates to Personal Progress Dashboard WITHOUT logging out
        at.button(key="profile_menu_dashboard_btn").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "progress_dashboard")
        self.assertTrue(at.session_state["auth_authenticated"])

        # Dropdown remains populated consistently on Progress Dashboard
        md_dash = " ".join(m.value for m in at.markdown)
        self.assertIn("alice.menu@example.com", md_dash)
        self.assertIn(expected_date, md_dash)

        # Explicit Logout ends session and returns to public_landing
        at.button(key="auth_logout_button").click().run()
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertFalse(at.session_state["auth_authenticated"])
        self.assertNotIn("alice.menu@example.com", " ".join(m.value for m in at.markdown))

        # Switching to Bob shows only Bob's data
        at_bob = self._login("bob.menu@example.com", "BobPass2")
        md_bob = " ".join(m.value for m in at_bob.markdown)
        self.assertIn("bob.menu@example.com", md_bob)
        self.assertNotIn("alice.menu@example.com", md_bob)

    def test_public_landing_has_no_profile_dropdown(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "public_landing"
        at.run()
        btn_keys = [b.key for b in at.button]
        self.assertNotIn("profile_menu_dashboard_btn", btn_keys)
        self.assertNotIn("auth_logout_button", btn_keys)


if __name__ == "__main__":
    unittest.main()
