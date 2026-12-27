"""Phase 6 – Complete Application Validation & Regression Tests.

Covers multi-user E2E flows, exact dashboard math verification, PDF text
inspection via PyMuPDF, audio/video edge cases, empty login validation,
SQLite integrity, and cross-page navigation checks on isolated temp DBs.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pymupdf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from streamlit.testing.v1 import AppTest

from src.interviewsense.analysis.audio_analysis import analyze_audio_behavior
from src.interviewsense.analysis.technical_evaluation import (
    evaluate_technical_interview,
    generate_combined_summary,
)
from src.interviewsense.analysis.video_analysis import (
    aggregate_video_analysis,
    analyze_frame,
)
from src.interviewsense.auth import (
    INVALID_CREDENTIALS_MESSAGE,
    authenticate_user,
    clear_all_server_sessions,
    register_user,
)
from src.interviewsense.core.insights import (
    generate_feedback,
    generate_mock_interview_summary,
)
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    db_connection,
    get_interview_sessions,
    get_session_answers,
    initialize_database,
)
from src.interviewsense.reports.hr_report_pdf import generate_hr_pdf_report
from src.interviewsense.reports.technical_report_pdf import generate_technical_pdf_report
from src.interviewsense.services.interview_history import (
    get_user_interview_details,
    save_completed_hr_interview,
    save_completed_technical_interview,
)
from src.interviewsense.services.progress_dashboard import (
    build_progress_dashboard_data,
    get_owned_interview_details,
)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


class TestPhase6EndToEndValidation(unittest.TestCase):
    """Cross-phase validation covering auth, DB, saving, dashboard math, and PDFs."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "phase6_e2e.db"
        self._env_patcher = mock.patch.dict(
            os.environ, {DB_PATH_ENV_VAR: str(self.db_path)}
        )
        self._env_patcher.start()
        initialize_database(self.db_path)

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def test_empty_login_and_registration_edge_cases(self) -> None:
        res_empty = authenticate_user("", "", db_path=self.db_path)
        self.assertFalse(res_empty.success)
        self.assertEqual(res_empty.message, INVALID_CREDENTIALS_MESSAGE)

        res_spaces = authenticate_user("   ", "   ", db_path=self.db_path)
        self.assertFalse(res_spaces.success)
        self.assertEqual(res_spaces.message, INVALID_CREDENTIALS_MESSAGE)

        for args in (
            ("", "a@example.com", "ValidPass1", "ValidPass1"),
            ("A", "a@example.com", "ValidPass1", "ValidPass1"),
            ("Alice", "bad-email", "ValidPass1", "ValidPass1"),
            ("Alice", "a@example.com", "short1", "short1"),
            ("Alice", "a@example.com", "NoDigitsHere", "NoDigitsHere"),
            ("Alice", "a@example.com", "12345678", "12345678"),
            ("Alice", "a@example.com", "ValidPass1", "Different2"),
        ):
            reg = register_user(*args, db_path=self.db_path)
            self.assertFalse(reg.success, msg=f"Should reject registration args={args!r}")

    def test_multi_user_isolation_exact_dashboard_math_and_pdfs(self) -> None:
        alice = register_user(
            "Alice PhaseSix", "alice6@example.com", "AlicePass6", "AlicePass6", db_path=self.db_path
        ).user
        bob = register_user(
            "Bob PhaseSix", "bob6@example.com", "BobPass6", "BobPass6", db_path=self.db_path
        ).user

        # Save HR interview for Alice
        hr_qs = ["Tell me about yourself"]
        hr_v = [
            {
                "face_detected": True,
                "eye_contact": "good",
                "movement": "low",
                "multiple_faces_detected": False,
                "face_presence_pct": 92.0,
                "face_position": "centered",
                "gaze_direction": "forward",
                "posture": "Upright",
                "total_frames": 10,
                "face_frames": 9,
            }
        ]
        hr_a = [
            {
                "transcribed_text": "I design reliable Python services and SQLite backends for production applications.",
                "word_count": 11,
                "words_per_minute": 130.0,
                "speech_rate": "Optimal",
                "filler_words": 0,
                "filler_details": {},
                "pauses": 0,
                "fluency_score": 92,
                "meaningful": True,
                "audio_available": True,
            }
        ]
        hr_scores = calculate_scores(hr_v, hr_a)
        hr_fb = generate_feedback(hr_scores)
        hr_summary = generate_mock_interview_summary(
            hr_qs, hr_v, hr_a, hr_scores, hr_fb, candidate_name="Alice PhaseSix"
        )
        s_alice_hr = save_completed_hr_interview(
            hr_summary,
            run_id="shared-run-id-6",
            user_id=alice["user_id"],
            db_path=self.db_path,
        )

        # Save Technical interview for Alice
        tech_qs = [
            {
                "question": "What is database normalization?",
                "domain": "Database Management Systems (DBMS)",
                "skill": "Normalization",
                "difficulty": "Intermediate",
                "question_type": "Conceptual",
                "expected_answer": "Normalization reduces data redundancy and improves data integrity through normal forms.",
                "key_concepts": ["redundancy", "integrity", "normal forms"],
                "important_points": ["Reduces redundancy", "Improves integrity"],
                "common_mistakes": [],
            }
        ]
        tech_ans = {
            0: {
                "answer_text": "Normalization organizes tables into normal forms to reduce data redundancy and protect data integrity.",
                "answer_method": "text",
            }
        }
        tech_eval = evaluate_technical_interview(tech_qs, tech_ans)
        tech_combined = generate_combined_summary(tech_eval, {}, {})
        s_alice_tech = save_completed_technical_interview(
            tech_eval,
            run_id="shared-tech-id-6",
            domain="Database Management Systems (DBMS)",
            skills=["Normalization"],
            difficulty="Intermediate",
            combined_summary=tech_combined,
            user_id=alice["user_id"],
            db_path=self.db_path,
        )

        # Verify PDF contents contain real user/interview text (not empty/corrupt)
        hr_pdf = generate_hr_pdf_report(hr_summary)
        self.assertTrue(hr_pdf.startswith(b"%PDF"))
        hr_pdf_text = _extract_pdf_text(hr_pdf)
        self.assertIn("Tell me about yourself", hr_pdf_text)
        self.assertIn("Alice PhaseSix", hr_pdf_text)

        tech_meta = {
            "candidate_name": "Alice PhaseSix",
            "domain": "Database Management Systems (DBMS)",
            "skills": ["Normalization"],
            "difficulty": "Intermediate",
            "total_questions": 1,
            "timestamp": "December 27, 2026 - 02:30 PM",
            "audio_analysis": {},
            "visual_analysis": {},
            "question_visual_results": {},
            "combined_summary": tech_combined,
            "improvement_roadmap": {},
        }
        tech_pdf = generate_technical_pdf_report(tech_meta, tech_eval)
        self.assertTrue(tech_pdf.startswith(b"%PDF"))
        tech_pdf_text = _extract_pdf_text(tech_pdf)
        self.assertIn("Normalization", tech_pdf_text)
        self.assertIn("Intermediate", tech_pdf_text)

        # Bob saves with the EXACT same run_id — must not collide with Alice
        s_bob_hr = save_completed_hr_interview(
            hr_summary,
            run_id="shared-run-id-6",
            user_id=bob["user_id"],
            db_path=self.db_path,
        )
        self.assertNotEqual(s_alice_hr["session_id"], s_bob_hr["session_id"])

        # Exact manual math check for Alice's dashboard
        expected_avg = round((float(s_alice_hr["total_score"]) + float(s_alice_tech["total_score"])) / 2.0, 1)
        expected_best = round(max(float(s_alice_hr["total_score"]), float(s_alice_tech["total_score"])), 1)
        alice_dash = build_progress_dashboard_data(user_id=alice["user_id"], db_path=self.db_path)
        self.assertEqual(alice_dash["overall_stats"]["total_completed"], 2)
        self.assertEqual(alice_dash["overall_stats"]["hr_count"], 1)
        self.assertEqual(alice_dash["overall_stats"]["technical_count"], 1)
        self.assertEqual(alice_dash["overall_stats"]["average_score"], expected_avg)
        self.assertEqual(alice_dash["overall_stats"]["best_score"], expected_best)
        self.assertTrue(alice_dash["type_comparison"]["can_compare"])

        # Bob sees only Bob's 1 session and CANNOT inspect Alice's sessions
        bob_dash = build_progress_dashboard_data(user_id=bob["user_id"], db_path=self.db_path)
        self.assertEqual(bob_dash["overall_stats"]["total_completed"], 1)
        self.assertIsNone(get_owned_interview_details(s_alice_hr["session_id"], user_id=bob["user_id"], db_path=self.db_path))
        self.assertIsNone(get_user_interview_details(s_alice_tech["session_id"], user_id=bob["user_id"], db_path=self.db_path))

        # Verify SQLite PRAGMA integrity_check passes on populated DB
        with db_connection(self.db_path) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check;").fetchone()[0], "ok")
            fk_issues = conn.execute("PRAGMA foreign_key_check;").fetchall()
            self.assertEqual(fk_issues, [])

    def test_audio_and_video_edge_cases(self) -> None:
        # Audio: empty, whitespace, filler words, pipeline failure
        silent = analyze_audio_behavior("   ", 15, audio_failed=False)
        self.assertEqual(silent["word_count"], 0)
        self.assertFalse(silent["meaningful"])
        self.assertTrue(silent["audio_available"])

        failed = analyze_audio_behavior("", 15, audio_failed=True)
        self.assertFalse(failed["audio_available"])

        fillers = analyze_audio_behavior("um uh like well I think uh SQL indexes help", 15)
        self.assertGreaterEqual(fillers["filler_words"], 3)
        self.assertGreater(fillers["words_per_minute"], 0)

        # Video: empty frame list and uniform black frame
        agg_empty = aggregate_video_analysis([])
        self.assertFalse(agg_empty["face_detected"])
        self.assertIn("posture", agg_empty)

        black = np.zeros((240, 320, 3), dtype=np.uint8)
        frame_res = analyze_frame(black)
        self.assertFalse(frame_res["face_detected"])

    def test_all_pages_auth_gating_and_navigation(self) -> None:
        # Every protected page redirects to login when unauthenticated
        for page in (
            "landing",
            "mode_selection",
            "technical_setup",
            "technical_submission",
            "technical_results",
            "results",
            "progress_dashboard",
        ):
            at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
            at.session_state["current_page"] = page
            at.run()
            self.assertEqual(len(at.exception), 0, msg=f"Exception on unauthenticated {page}")
            self.assertEqual(at.session_state["current_page"], "login")

        # Register & log in through UI, visit Landing -> Mode Selection -> Dashboard -> Logout
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20).run()
        at.button(key="goto_register_button").click().run()
        at.text_input(key="register_name_input").set_value("Nav Tester")
        at.text_input(key="register_email_input").set_value("nav6@example.com")
        at.text_input(key="register_password_input").set_value("NavPass123")
        at.text_input(key="register_confirm_password_input").set_value("NavPass123")
        next(b for b in at.button if b.label == "Register").click().run()
        self.assertEqual(at.session_state["current_page"], "login")

        at.text_input(key="login_email_input").set_value("nav6@example.com")
        at.text_input(key="login_password_input").set_value("NavPass123")
        next(b for b in at.button if b.label == "Log In").click().run()
        self.assertEqual(at.session_state["current_page"], "landing")
        self.assertEqual(len(at.exception), 0)

        # Open dashboard from Landing, return Home
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(at.session_state["current_page"], "progress_dashboard")
        self.assertEqual(len(at.exception), 0)
        at.button(key="pd_back_home").click().run()
        self.assertEqual(at.session_state["current_page"], "landing")

        # Open Mode Selection from Landing, open Technical Setup, open Dashboard
        next(b for b in at.button if b.label == "Start Interview").click().run()
        self.assertEqual(at.session_state["current_page"], "mode_selection")
        self.assertEqual(len(at.exception), 0)
        at.button(key="btn_start_tech").click().run()
        self.assertEqual(at.session_state["current_page"], "technical_setup")
        self.assertEqual(len(at.exception), 0)

        # Logout clears auth state and blocks protected routes again
        at.button(key="auth_logout_button").click().run()
        self.assertEqual(at.session_state["current_page"], "login")
        self.assertFalse(at.session_state["auth_authenticated"])


if __name__ == "__main__":
    unittest.main()
