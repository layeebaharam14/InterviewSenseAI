"""End-to-end tests for the two-stage Public -> Auth -> Private application flow.

Verifies:
- Branded splash screen shows once (~2s default) then transitions to public landing
- Public Home, About, Features (12 items), and Guidelines work without logging in
- No radio buttons, user profile, or Logout button on the public landing page
- "Let's Get Started ->" navigates to Login/Register
- Successful login and registration both navigate to the private Home page
- Private Home preserves Start Interview, Progress Dashboard, Profile name & Logout
  and hides public Home/About/Features/Guidelines navigation
- Logout redirects back to the public landing page and hides private data
- Unauthenticated direct access to every protected route redirects to Login
- User A -> Logout -> User B keeps interview data strictly isolated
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
from src.interviewsense.ui.splash import SPLASH_DURATION_SECONDS


class TestPublicPrivateFlow(unittest.TestCase):
    """Comprehensive tests for Splash -> Public Landing -> Auth -> Private Home."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "flow_test.db"
        self._env_patcher = mock.patch.dict(
            os.environ, {DB_PATH_ENV_VAR: str(self.db_path)}
        )
        self._env_patcher.start()
        initialize_database(self.db_path)

        self.user_a = register_user(
            "Alice Flow", "alice.flow@example.com", "AlicePass1", "AlicePass1", db_path=self.db_path
        ).user
        self.user_b = register_user(
            "Bob Flow", "bob.flow@example.com", "BobPass2", "BobPass2", db_path=self.db_path
        ).user
        create_interview_session(
            self.user_a["user_id"],
            "HR",
            interview_date="2026-12-20T10:00:00Z",
            status="completed",
            total_score=84.0,
            feedback_summary="Alice secret session",
            db_path=self.db_path,
        )

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def test_splash_runs_once_and_transitions_to_public_landing(self) -> None:
        self.assertEqual(SPLASH_DURATION_SECONDS, 2.0)

        with mock.patch("src.interviewsense.ui.splash.time.sleep") as mock_sleep:
            at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20).run()

            self.assertEqual(len(at.exception), 0)
            splash_sleeps = [c for c in mock_sleep.call_args_list if c.args == (2.0,)]
            self.assertEqual(len(splash_sleeps), 1)
            self.assertTrue(at.session_state["splash_shown"])
            self.assertEqual(at.session_state["current_page"], "public_landing")

            # Subsequent reruns and tab switches must NOT replay the splash screen
            at.button(key="btn_pub_nav_about").click().run()
            self.assertEqual(len(at.exception), 0)
            self.assertEqual(at.session_state["public_tab"], "About")
            splash_sleeps_after = [c for c in mock_sleep.call_args_list if c.args == (2.0,)]
            self.assertEqual(len(splash_sleeps_after), 1)

    def test_public_sections_no_radio_no_profile_and_cta_opens_auth(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertEqual(len(at.radio), 0)

        # Public landing must NOT expose Logout or user profile
        keys = [b.key for b in at.button]
        self.assertNotIn("auth_logout_button", keys)
        self.assertIn("btn_pub_header_cta", keys)
        self.assertIn("btn_pub_hero_start", keys)
        self.assertIn("btn_pub_hero_explore", keys)

        md = " ".join(m.value for m in at.markdown)
        self.assertIn("AI Interview Platform", md)
        self.assertIn("Welcome to", md)
        self.assertIn("InterviewSense", md)
        self.assertIn("Real-Time Interview Performance Analyzer", md)
        self.assertIn(
            "Practice HR and Technical interviews in a realistic environment, receive",
            md,
        )
        self.assertIn("Mock Interviews", md)
        self.assertIn("HR &amp; Technical", md)
        self.assertIn("Performance", md)
        self.assertIn("Analysis", md)
        self.assertIn("Progress", md)
        self.assertIn("Tracking", md)
        self.assertIn("Detailed", md)
        self.assertIn("PDF Reports", md)
        # Exactly one seamless hero robot <img> rendered; video robot hidden to avoid duplication
        self.assertEqual(md.count("<img "), 1)
        self.assertIn("InterviewSense AI Robot Assistant", md)
        self.assertIn("#bg-video", md)
        self.assertIn("display: none !important;", md)

        # Hero "Explore Features" button switches to Features tab (all 8 capability sections)
        at.button(key="btn_pub_hero_explore").click().run()
        self.assertEqual(at.session_state["public_tab"], "Features")
        feat_md = " ".join(m.value for m in at.markdown)
        self.assertIn("Explore Our Capabilities", feat_md)
        self.assertIn("Powerful Features for", feat_md)
        self.assertIn("HR Mock Interview", feat_md)
        self.assertIn("Technical Interview", feat_md)
        self.assertIn("Audio Analysis", feat_md)
        self.assertIn("Video-Based Visual Analysis", feat_md)
        self.assertIn("Technical Answer Evaluation", feat_md)
        self.assertIn("Performance Scoring &amp; Feedback", feat_md)
        self.assertIn("Personal Progress Dashboard", feat_md)
        self.assertIn("Downloadable PDF Reports", feat_md)
        self.assertNotIn("85%", feat_md)
        self.assertIn("Illustrative", feat_md)

        # Guidelines section shows redesigned Your Interview Guide content
        at.button(key="btn_pub_nav_guidelines").click().run()
        self.assertEqual(at.session_state["public_tab"], "Guidelines")
        guide_md = " ".join(m.value for m in at.markdown)
        self.assertIn("Your Interview Guide", guide_md)
        self.assertIn("Prepare Your", guide_md)
        self.assertIn("Select the Right", guide_md)
        self.assertIn("Make Every Answer", guide_md)

        # "Let's Get Started ->" opens Login page
        at.button(key="btn_pub_header_cta").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

    def test_about_page_all_sections_content_and_cta(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["public_tab"] = "About"
        at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertEqual(at.session_state["public_tab"], "About")

        md = " ".join(m.value for m in at.markdown)
        # Hero + two paragraphs
        self.assertIn("About InterviewSense", md)
        self.assertIn("AI-based mock interview and performance analysis platform", md)
        self.assertIn("analyses candidates' responses using speech and visual indicators", md)
        # Why We Built + Our Objective
        self.assertIn("Why We Built InterviewSense", md)
        self.assertIn("Opportunities to practise realistic interviews.", md)
        self.assertIn("Our Solution:", md)
        self.assertIn("Our <span>Objective</span>", md)
        self.assertIn("Prepare more effectively for real-world interviews.", md)
        # 5-step workflow
        for step_title in (
            "Choose Interview Type",
            "Conduct the Interview",
            "Performance Analysis",
            "Results &amp; Feedback",
            "Track Your Progress",
        ):
            self.assertIn(step_title, md)
        # 4 difference cards
        for diff_title in (
            "Interactive Interviews",
            "Multimodal Analysis",
            "Progress Tracking",
            "Detailed Reports",
        ):
            self.assertIn(diff_title, md)
        # 4 audience categories
        self.assertIn("Designed for", md)
        self.assertIn("Engineering and college students preparing for placements.", md)
        self.assertIn("Fresh graduates preparing for job interviews.", md)
        self.assertIn("Job seekers practising technical and HR questions.", md)
        self.assertIn("Candidates who want to monitor and improve their interview performance.", md)
        # Exactly one hero robot + clipboard + target (no duplicate robot!)
        self.assertEqual(md.count("InterviewSense AI Robot Assistant"), 1)
        self.assertEqual(md.count("<img "), 3)
        # Final CTA button routes to login
        self.assertIn("Ready to improve your", md)
        at.button(key="btn_pub_cta_about").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

    def test_private_home_hides_public_nav_and_logout_returns_to_public(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "login"
        at.run()

        # Login as Alice
        at.text_input(key="login_email_input").set_value("alice.flow@example.com")
        at.text_input(key="login_password_input").set_value("AlicePass1")
        next(b for b in at.button if b.label == "Log In").click().run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")

        # Private Home has Start Interview, Progress Dashboard, Alice's name & Logout — NO public nav!
        btn_keys = [b.key for b in at.button]
        self.assertIn("btn_hero_start_interview", btn_keys)
        self.assertIn("btn_open_progress_dashboard", btn_keys)
        self.assertIn("auth_logout_button", btn_keys)
        for pub_key in ("btn_nav_home", "btn_nav_about", "btn_nav_features", "btn_nav_guidelines", "btn_pub_nav_home"):
            self.assertNotIn(pub_key, btn_keys)
        self.assertIn("Alice Flow", " ".join(m.value for m in at.markdown))

        # Logout redirects to public_landing without private data
        at.button(key="auth_logout_button").click().run()
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertFalse(at.session_state["auth_authenticated"])
        self.assertNotIn("Alice Flow", " ".join(m.value for m in at.markdown))
        self.assertNotIn("Alice secret session", " ".join(m.value for m in at.markdown))

        # Log in as Bob -> Bob's dashboard must NOT contain Alice's data
        at.button(key="btn_pub_header_cta").click().run()
        at.text_input(key="login_email_input").set_value("bob.flow@example.com")
        at.text_input(key="login_password_input").set_value("BobPass2")
        next(b for b in at.button if b.label == "Log In").click().run()
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(at.session_state["current_page"], "progress_dashboard")
        self.assertIn("pd_empty_start", [b.key for b in at.button])

    def test_registration_auto_logs_in_to_private_home(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "register"
        at.run()

        at.text_input(key="register_name_input").set_value("New Visitor")
        at.text_input(key="register_email_input").set_value("new.visitor@example.com")
        at.text_input(key="register_password_input").set_value("VisitorPass9")
        at.text_input(key="register_confirm_password_input").set_value("VisitorPass9")
        next(b for b in at.button if b.label == "Register").click().run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "landing")
        self.assertTrue(at.session_state["auth_authenticated"])
        self.assertIn("New Visitor", " ".join(m.value for m in at.markdown))

    def test_features_page_all_sections_illustrations_and_ctas(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["public_tab"] = "Features"
        at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertEqual(at.session_state["public_tab"], "Features")

        md = " ".join(m.value for m in at.markdown)
        for bad in ("<pre", "<code", "```"):
            self.assertNotIn(bad, md.lower())
        # Hero, wave, 8 cards, no fabricated 85%, final CTA
        self.assertIn("Explore Our Capabilities", md)
        self.assertIn("Smarter Interview <span>Preparation</span>", md)
        self.assertIn("Interactive <span>Mock Interviews</span>", md)
        self.assertIn("Your Next Interview Starts Here.", md)
        self.assertIn("Practise. Analyse. Improve. Succeed.", md)
        self.assertNotIn("85%", md)
        self.assertIn("Illustrative", md)
        self.assertEqual(md.count("InterviewSense AI Robot Assistant"), 1)
        # 1 robot + 7 extracted card images + 1 bottom target = 9 embedded PNGs
        self.assertEqual(md.count("data:image/png;base64,"), 9)
        self.assertIn("st-key-pub_tab_Features", md)

        # Bottom CTA routes to login
        at.button(key="btn_pub_cta_features").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

    def test_guidelines_page_all_sections_table_and_cta(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["splash_shown"] = True
        at.session_state["public_tab"] = "Guidelines"
        at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "public_landing")
        self.assertEqual(at.session_state["public_tab"], "Guidelines")

        md = " ".join(m.value for m in at.markdown)
        for bad in ("<pre", "<code", "```"):
            self.assertNotIn(bad, md.lower())
        # Hero
        self.assertIn("Your Interview Guide", md)
        self.assertIn("Interview <span>Experience</span>", md)
        # 7 Environment cards
        for env_title in (
            "Choose a Quiet Environment",
            "Check Your Microphone",
            "Check Your Webcam",
            "Stable Internet Connection",
            "Allow Permissions",
            "Camera Position",
            "Proper Lighting",
        ):
            self.assertIn(env_title, md)
        # Modes & Answer guidelines
        self.assertIn("HR Mock Interview", md)
        self.assertIn("Technical Interview", md)
        self.assertIn("Listen carefully to each question.", md)
        self.assertIn("Take your time to think before answering.", md)
        # 4 Analysis table rows + note strip
        for row_label in (
            "Audio Analysis",
            "Video Analysis",
            "Technical Evaluation",
            "Overall Feedback",
        ):
            self.assertIn(row_label, md)
        self.assertIn("should not be treated as psychological or medical assessments", md)
        # Performance review & 6 practice tips
        self.assertIn("Use the Personal Progress Dashboard to compare attempts.", md)
        for tip_title in (
            "Be Consistent",
            "Be Natural",
            "Be Clear",
            "Be Honest",
            "Learn From Feedback",
            "Track Your Growth",
        ):
            self.assertIn(tip_title, md)
        # Technical requirements & final CTA
        self.assertIn("Technical Requirements", md)
        self.assertIn("A stable internet connection is required for live speech-to-text", md)
        self.assertIn("You're Ready to Begin!", md)
        self.assertIn("Prepare. Practise. Improve. Succeed.", md)
        self.assertIn("st-key-pub_tab_Guidelines", md)
        # 4 embedded PNGs: guide_robot + feat_hr + guide_report + about_target
        self.assertEqual(md.count("data:image/png;base64,"), 4)

        at.button(key="btn_pub_cta_guidelines").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

    def test_protected_routes_blocked_when_unauthenticated(self) -> None:
        for page in (
            "landing",
            "mode_selection",
            "interview",
            "results",
            "technical_setup",
            "technical_submission",
            "technical_results",
            "progress_dashboard",
        ):
            at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
            at.session_state["splash_shown"] = True
            at.session_state["current_page"] = page
            at.run()
            self.assertEqual(len(at.exception), 0, msg=f"Exception on {page}")
            self.assertEqual(at.session_state["current_page"], "login", msg=f"{page} not gated!")


if __name__ == "__main__":
    unittest.main()
