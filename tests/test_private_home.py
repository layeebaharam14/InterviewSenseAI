"""Tests for the redesigned authenticated private Home page.

Covers:
- Dynamic welcome greeting using authenticated user's name
- Background video preservation (NOT hidden on private Home)
- Fixed private header (NO public nav links, dynamic profile + Logout)
- Removal of Recent Interview Activity section from Home page
- Live SQLite stats (completed only; NULL excluded from average; incomplete/cancelled excluded)
- Empty state for new user (0 / 0 / 0 / N/A, "Your interview journey starts here!")
- Strict multi-user isolation
- Navigation triggers: Start Practising -> mode_selection, View My Progress -> progress_dashboard, Logout -> public_landing
"""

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
from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    create_interview_session,
    initialize_database,
)


class TestPrivateHomeRedesign(unittest.TestCase):
    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "private_home.db"
        self._env_patcher = mock.patch.dict(os.environ, {DB_PATH_ENV_VAR: str(self.db_path)})
        self._env_patcher.start()
        initialize_database(self.db_path)

        self.alice = register_user(
            "Alice Mercer", "alice.home@example.com", "AlicePass1", "AlicePass1", db_path=self.db_path
        ).user
        self.bob = register_user(
            "Bob Empty", "bob.home@example.com", "BobPass2", "BobPass2", db_path=self.db_path
        ).user

        # Alice: 4 completed (1 NULL score) + 1 in_progress + 1 cancelled
        create_interview_session(
            self.alice["user_id"], "HR", interview_date="2026-12-01T09:00:00Z",
            status="completed", total_score=70.0, feedback_summary="Oldest completed HR", db_path=self.db_path,
        )
        create_interview_session(
            self.alice["user_id"], "Technical", interview_date="2026-12-05T10:00:00Z",
            status="completed", total_score=80.0, feedback_summary="Solid SQL basics", db_path=self.db_path,
        )
        create_interview_session(
            self.alice["user_id"], "HR", interview_date="2026-12-10T11:00:00Z",
            status="completed", total_score=None, feedback_summary="No audio HR session", db_path=self.db_path,
        )
        create_interview_session(
            self.alice["user_id"], "Technical", interview_date="2026-12-15T12:00:00Z",
            status="completed", total_score=90.0, feedback_summary="Newest Python mastery", db_path=self.db_path,
        )
        create_interview_session(
            self.alice["user_id"], "HR", interview_date="2026-12-16T12:00:00Z",
            status="in_progress", total_score=100.0, feedback_summary="Should be excluded", db_path=self.db_path,
        )
        create_interview_session(
            self.alice["user_id"], "Technical", interview_date="2026-12-17T12:00:00Z",
            status="cancelled", total_score=10.0, feedback_summary="Should be excluded", db_path=self.db_path,
        )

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

    def test_empty_user_state_and_navigation(self) -> None:
        at = self._login("bob.home@example.com", "BobPass2")
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")

        md = " ".join(m.value for m in at.markdown)
        self.assertIn("Welcome back,", md)
        self.assertIn("Bob Empty", md)
        self.assertIn("Your interview journey starts here!", md)
        self.assertIn("N/A", md)
        # Recent Interview Activity must NOT be displayed on the Home page
        self.assertNotIn("Recent Interview", md)
        self.assertNotIn("No interviews yet", md)
        self.assertNotIn("Newest Python mastery", md)
        self.assertNotIn("Solid SQL basics", md)

        # Background video must NOT be hidden on private Home
        self.assertIn('id="bg-video"', md)
        self.assertNotIn("#bg-video {\n    display: none", md)
        self.assertNotIn("#bg-video{display:none", md)

        # No public navigation links and no View All History button on private Home
        keys = [b.key for b in at.button]
        for k in (
            "btn_pub_nav_home",
            "btn_pub_nav_about",
            "btn_pub_nav_features",
            "btn_pub_nav_guidelines",
            "btn_view_all_history",
            "btn_empty_start_interview",
        ):
            self.assertNotIn(k, keys)

        # Start Interview routes to mode_selection
        at.button(key="btn_hero_start_interview").click().run()
        self.assertEqual(at.session_state["current_page"], "mode_selection")

    def test_populated_stats_no_recent_activity_and_routes(self) -> None:
        at = self._login("alice.home@example.com", "AlicePass1")
        self.assertEqual(len(at.exception), 0)
        md = " ".join(m.value for m in at.markdown)

        # Alice: 4 completed (2 HR, 2 Technical), valid scores = [70, 80, 90] -> avg = 80.0/100
        self.assertIn("Alice Mercer", md)
        self.assertIn("80.0/100", md)
        self.assertIn("3 scored completed interview(s)", md)
        # Recent Interview Activity section & individual session records must NOT appear on Home
        self.assertNotIn("Recent Interview", md)
        self.assertNotIn("Newest Python mastery", md)
        self.assertNotIn("No audio HR session", md)
        self.assertNotIn("Solid SQL basics", md)
        self.assertNotIn("Oldest completed HR", md)
        self.assertNotIn("Should be excluded", md)
        self.assertIn("Every Interview Makes You Better.", md)

        # View My Progress -> progress_dashboard
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(at.session_state["current_page"], "progress_dashboard")

        # Return to private Home & test Start Practising + Logout
        at.session_state["current_page"] = "landing"
        at.run()
        at.button(key="btn_hero_start_interview").click().run()
        self.assertEqual(at.session_state["current_page"], "mode_selection")

        at.session_state["current_page"] = "landing"
        at.run()
        at.button(key="auth_logout_button").click().run()
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertNotIn("Alice Mercer", " ".join(m.value for m in at.markdown))


if __name__ == "__main__":
    unittest.main()
