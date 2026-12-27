"""Automated tests for Phase 4 – Interview History and Automatic Saving.

All tests run against isolated temporary SQLite databases via
``tempfile.TemporaryDirectory`` and ``INTERVIEWSENSE_DB_PATH`` so the real
project database is never modified.
"""

from __future__ import annotations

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

from src.interviewsense.analysis.technical_evaluation import (
    evaluate_technical_interview,
    generate_combined_summary,
)
from src.interviewsense.auth import (
    clear_all_server_sessions,
    login_user_session,
    register_user,
)
from src.interviewsense.core.insights import (
    generate_feedback,
    generate_mock_interview_summary,
)
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    get_interview_sessions,
    get_session_answers,
    initialize_database,
    update_interview_session,
)
from src.interviewsense.reports.hr_report_pdf import generate_hr_pdf_report
from src.interviewsense.reports.technical_report_pdf import generate_technical_pdf_report
from src.interviewsense.services.interview_history import (
    clear_saved_run_registry,
    get_user_interview_details,
    get_user_interview_history,
    save_completed_hr_interview,
    save_completed_technical_interview,
)


def _sample_hr_payload():
    questions = [
        "Tell me about yourself",
        "Describe a challenge you solved.",
    ]
    video_results = [
        {
            "face_detected": True,
            "eye_contact": "good",
            "movement": "low",
            "multiple_faces_detected": False,
            "face_presence_pct": 95.0,
            "face_position": "centered",
            "gaze_direction": "forward",
            "posture": "Upright",
            "total_frames": 15,
            "face_frames": 14,
        },
        {
            "face_detected": True,
            "eye_contact": "average",
            "movement": "medium",
            "multiple_faces_detected": False,
            "face_presence_pct": 85.0,
            "face_position": "centered",
            "gaze_direction": "forward",
            "posture": "Neutral",
            "total_frames": 15,
            "face_frames": 13,
        },
    ]
    audio_results = [
        {
            "transcribed_text": "I am a computer science graduate who enjoys building reliable backend systems.",
            "word_count": 12,
            "words_per_minute": 128.0,
            "speech_rate": "Optimal",
            "filler_words": 0,
            "filler_details": {},
            "pauses": 0,
            "fluency_score": 90,
            "meaningful": True,
            "audio_available": True,
        },
        {
            "transcribed_text": "",
            "word_count": 0,
            "words_per_minute": 0.0,
            "speech_rate": "Silent",
            "filler_words": 0,
            "filler_details": {},
            "pauses": 0,
            "fluency_score": 0,
            "meaningful": False,
            "audio_available": True,
        },
    ]
    scores = calculate_scores(video_results, audio_results)
    feedback = generate_feedback(scores)
    summary = generate_mock_interview_summary(
        questions=questions,
        video_results=video_results,
        audio_results=audio_results,
        scores=scores,
        feedback=feedback,
        candidate_name="Alice Tester",
    )
    return questions, video_results, audio_results, summary


def _sample_technical_payload():
    questions = [
        {
            "question": "Explain ACID properties in database management systems.",
            "domain": "Database Management Systems (DBMS)",
            "skill": "Transactions",
            "difficulty": "Intermediate",
            "question_type": "Conceptual",
            "expected_answer": (
                "ACID stands for Atomicity, Consistency, Isolation, and Durability. "
                "Atomicity means all-or-nothing, consistency preserves constraints, "
                "isolation separates concurrent transactions, and durability persists committed data."
            ),
            "key_concepts": ["atomicity", "consistency", "isolation", "durability"],
            "important_points": [
                "Transactions are all or nothing",
                "Database constraints remain valid",
                "Concurrent transactions are isolated",
                "Committed changes survive crashes",
            ],
            "common_mistakes": [],
        },
        {
            "question": "What is a foreign key constraint?",
            "domain": "Database Management Systems (DBMS)",
            "skill": "SQL",
            "difficulty": "Beginner",
            "question_type": "Conceptual",
            "expected_answer": (
                "A foreign key links a column in one table to the primary key of another "
                "table to enforce referential integrity."
            ),
            "key_concepts": ["foreign key", "primary key", "referential integrity"],
            "important_points": [
                "References a primary or unique key",
                "Prevents orphan rows",
            ],
            "common_mistakes": [],
        },
    ]
    answers = {
        0: {
            "answer_text": (
                "ACID stands for atomicity, consistency, isolation, and durability. "
                "Transactions are all or nothing, keep database constraints valid, "
                "isolate concurrent access, and committed data survives crashes."
            ),
            "answer_method": "text",
        },
        1: {"answer_text": "", "answer_method": "text"},
    }
    eval_results = evaluate_technical_interview(questions, answers)
    combined = generate_combined_summary(eval_results, {}, {})
    return questions, answers, eval_results, combined


class TestInterviewHistoryService(unittest.TestCase):
    """Unit tests for automatic saving, isolation, idempotency, and incomplete handling."""

    def setUp(self) -> None:
        clear_saved_run_registry()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "phase4_test.db"
        initialize_database(self.db_path)

        self.user_a = register_user(
            "Alice Owner", "alice@example.com", "AlicePass1", "AlicePass1", db_path=self.db_path
        ).user
        self.user_b = register_user(
            "Bob Other", "bob@example.com", "BobPass2", "BobPass2", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        clear_saved_run_registry()
        self._tmp_dir.cleanup()

    def test_1_completed_hr_interview_saved_with_details(self) -> None:
        _, _, _, summary = _sample_hr_payload()
        saved = save_completed_hr_interview(
            summary,
            run_id="hr-run-1",
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
            is_complete=True,
        )
        self.assertIsNotNone(saved)
        self.assertEqual(saved["interview_type"], "HR")
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(saved["user_id"], self.user_a["user_id"])
        self.assertIsNotNone(saved["interview_date"])
        self.assertEqual(saved["total_score"], float(summary["overall_score"]))
        self.assertIn("Verdict:", saved["feedback_summary"])

        answers = get_session_answers(
            saved["session_id"], user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertEqual(len(answers), 2)
        self.assertEqual(answers[0]["question"], "Tell me about yourself")
        self.assertIn("computer science graduate", answers[0]["submitted_answer"])
        # Existing HR evaluator does not invent a per-question overall numeric score
        self.assertIsNone(answers[0]["score"])
        self.assertIn("Speech Telemetry:", answers[0]["feedback"])
        # Silent second question stores NULL instead of fake transcript text
        self.assertIsNone(answers[1]["submitted_answer"])
        self.assertIn("silent", answers[1]["feedback"])

        # Existing PDF report generation continues to work
        pdf_bytes = generate_hr_pdf_report(summary)
        self.assertIsInstance(pdf_bytes, (bytes, bytearray))
        self.assertTrue(len(pdf_bytes) > 100)

    def test_2_completed_technical_interview_saved_with_details(self) -> None:
        _, _, eval_results, combined = _sample_technical_payload()
        saved = save_completed_technical_interview(
            eval_results,
            run_id="tech-run-1",
            domain="Database Management Systems (DBMS)",
            skills=["Transactions", "SQL"],
            difficulty="Intermediate",
            combined_summary=combined,
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
            is_complete=True,
        )
        self.assertIsNotNone(saved)
        self.assertEqual(saved["interview_type"], "Technical")
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(saved["user_id"], self.user_a["user_id"])
        self.assertIsNotNone(saved["interview_date"])
        self.assertEqual(saved["total_score"], float(eval_results["overall_score"]))
        self.assertIn("Domain: Database Management Systems (DBMS)", saved["feedback_summary"])
        self.assertIn("Difficulty: Intermediate", saved["feedback_summary"])
        self.assertIn("Skills: Transactions, SQL", saved["feedback_summary"])
        self.assertIn("Performance Level:", saved["feedback_summary"])

        answers = get_session_answers(
            saved["session_id"], user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertEqual(len(answers), 2)
        self.assertGreater(answers[0]["score"], 0)
        self.assertIn("atomicity", answers[0]["submitted_answer"].lower())
        self.assertIn("Criteria:", answers[0]["feedback"])
        self.assertIn("Evaluation:", answers[0]["feedback"])
        # Unanswered second question stores NULL answer and 0 score from evaluator
        self.assertIsNone(answers[1]["submitted_answer"])
        self.assertEqual(answers[1]["score"], 0.0)

        # Existing Technical PDF report generation continues to work
        session_meta = {
            "candidate_name": "Alice Tester",
            "domain": "Database Management Systems (DBMS)",
            "skills": ["Transactions", "SQL"],
            "difficulty": "Intermediate",
            "total_questions": eval_results["total_questions"],
            "timestamp": "December 27, 2026 - 02:00 PM",
            "audio_analysis": {},
            "visual_analysis": {},
            "question_visual_results": {},
            "combined_summary": combined,
            "improvement_roadmap": {},
        }
        pdf_bytes = generate_technical_pdf_report(session_meta, eval_results)
        self.assertIsInstance(pdf_bytes, (bytes, bytearray))
        self.assertTrue(len(pdf_bytes) > 100)

    def test_3_user_isolation_and_cross_user_protection(self) -> None:
        _, _, _, hr_summary = _sample_hr_payload()
        _, _, tech_results, tech_combined = _sample_technical_payload()

        s_a = save_completed_hr_interview(
            hr_summary, run_id="iso-a", user_id=self.user_a["user_id"], db_path=self.db_path
        )
        s_b = save_completed_technical_interview(
            tech_results,
            run_id="iso-b",
            domain="DBMS",
            skills=["SQL"],
            difficulty="Beginner",
            combined_summary=tech_combined,
            user_id=self.user_b["user_id"],
            db_path=self.db_path,
        )

        hist_a = get_user_interview_history(user_id=self.user_a["user_id"], db_path=self.db_path)
        hist_b = get_user_interview_history(user_id=self.user_b["user_id"], db_path=self.db_path)
        self.assertEqual([s["session_id"] for s in hist_a], [s_a["session_id"]])
        self.assertEqual([s["session_id"] for s in hist_b], [s_b["session_id"]])

        # Cross-user detail access and updates must fail
        self.assertIsNone(
            get_user_interview_details(
                s_b["session_id"], user_id=self.user_a["user_id"], db_path=self.db_path
            )
        )
        self.assertIsNone(
            get_user_interview_details(
                s_a["session_id"], user_id=self.user_b["user_id"], db_path=self.db_path
            )
        )
        self.assertIsNone(
            update_interview_session(
                s_b["session_id"],
                user_id=self.user_a["user_id"],
                total_score=1.0,
                db_path=self.db_path,
            )
        )
        # Unauthenticated calls return empty/None
        self.assertEqual(get_user_interview_history(db_path=self.db_path), [])
        self.assertIsNone(get_user_interview_details(s_a["session_id"], db_path=self.db_path))

    def test_4_duplicate_saves_prevented_and_new_run_saves_separately(self) -> None:
        _, _, _, hr_summary = _sample_hr_payload()
        first = save_completed_hr_interview(
            hr_summary, run_id="dup-run", user_id=self.user_a["user_id"], db_path=self.db_path
        )
        second = save_completed_hr_interview(
            hr_summary, run_id="dup-run", user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertEqual(first["session_id"], second["session_id"])

        all_a = get_interview_sessions(self.user_a["user_id"], db_path=self.db_path)
        self.assertEqual(len(all_a), 1)
        self.assertEqual(len(get_session_answers(first["session_id"], db_path=self.db_path)), 2)

        # A distinct run_id creates a separate completed interview record
        third = save_completed_hr_interview(
            hr_summary, run_id="dup-run-2", user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertNotEqual(third["session_id"], first["session_id"])
        self.assertEqual(len(get_interview_sessions(self.user_a["user_id"], db_path=self.db_path)), 2)

    def test_5_incomplete_interviews_not_saved_as_completed(self) -> None:
        _, _, _, hr_summary = _sample_hr_payload()
        _, _, tech_results, _ = _sample_technical_payload()

        self.assertIsNone(
            save_completed_hr_interview(
                hr_summary,
                run_id="inc-hr",
                user_id=self.user_a["user_id"],
                db_path=self.db_path,
                is_complete=False,
            )
        )
        self.assertIsNone(
            save_completed_technical_interview(
                tech_results,
                run_id="inc-tech",
                user_id=self.user_a["user_id"],
                db_path=self.db_path,
                is_complete=False,
            )
        )
        # Empty question payload also rejected
        self.assertIsNone(
            save_completed_hr_interview(
                {"total_questions": 0, "question_evaluations": []},
                run_id="empty-hr",
                user_id=self.user_a["user_id"],
                db_path=self.db_path,
                is_complete=True,
            )
        )
        self.assertEqual(get_interview_sessions(self.user_a["user_id"], db_path=self.db_path), [])

    def test_6_partial_failure_rolls_back_atomically(self) -> None:
        _, _, _, hr_summary = _sample_hr_payload()
        with mock.patch(
            "src.interviewsense.services.interview_history.save_interview_answer",
            side_effect=[{"answer_id": 1}, ValueError("Simulated answer failure")],
        ):
            res = save_completed_hr_interview(
                hr_summary,
                run_id="rollback-run",
                user_id=self.user_a["user_id"],
                db_path=self.db_path,
                is_complete=True,
            )
        self.assertIsNone(res)
        self.assertEqual(get_interview_sessions(self.user_a["user_id"], db_path=self.db_path), [])

        # Because the transaction rolled back, run_id must remain unclaimed so retry succeeds.
        retry = save_completed_hr_interview(
            hr_summary,
            run_id="rollback-run",
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
            is_complete=True,
        )
        self.assertIsNotNone(retry)
        self.assertEqual(retry["status"], "completed")
        self.assertEqual(len(get_session_answers(retry["session_id"], db_path=self.db_path)), 2)

    def test_7_persistent_idempotency_survives_simulated_server_restart(self) -> None:
        import importlib
        import src.interviewsense.services.interview_history as ih_mod

        _, _, _, hr_summary = _sample_hr_payload()
        _, _, tech_results, tech_combined = _sample_technical_payload()

        saved_hr_1 = save_completed_hr_interview(
            hr_summary,
            run_id="restart-hr-run",
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )
        saved_tech_1 = save_completed_technical_interview(
            tech_results,
            run_id="restart-tech-run",
            domain="DBMS",
            skills=["Transactions", "SQL"],
            difficulty="Intermediate",
            combined_summary=tech_combined,
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )
        self.assertIsNotNone(saved_hr_1)
        self.assertIsNotNone(saved_tech_1)

        # Simulate a full Python server restart by reloading the service module fresh.
        reloaded = importlib.reload(ih_mod)
        saved_hr_2 = reloaded.save_completed_hr_interview(
            hr_summary,
            run_id="restart-hr-run",
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )
        saved_tech_2 = reloaded.save_completed_technical_interview(
            tech_results,
            run_id="restart-tech-run",
            domain="DBMS",
            skills=["Transactions", "SQL"],
            difficulty="Intermediate",
            combined_summary=tech_combined,
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )

        self.assertEqual(saved_hr_1["session_id"], saved_hr_2["session_id"])
        self.assertEqual(saved_tech_1["session_id"], saved_tech_2["session_id"])
        self.assertEqual(len(get_interview_sessions(self.user_a["user_id"], db_path=self.db_path)), 2)

        # Different user using the exact same run_id saves independently (user-scoped).
        bob_same_run = reloaded.save_completed_hr_interview(
            hr_summary,
            run_id="restart-hr-run",
            user_id=self.user_b["user_id"],
            db_path=self.db_path,
        )
        self.assertNotEqual(bob_same_run["session_id"], saved_hr_1["session_id"])
        self.assertEqual(len(get_interview_sessions(self.user_b["user_id"], db_path=self.db_path)), 1)

    def test_8_concurrent_duplicate_run_error_recovers_existing_session(self) -> None:
        from src.interviewsense.database import DuplicateRunError

        _, _, _, hr_summary = _sample_hr_payload()
        existing = save_completed_hr_interview(
            hr_summary,
            run_id="race-run",
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )
        # Simulate another worker committing between initial lookup and INSERT
        with mock.patch(
            "src.interviewsense.services.interview_history._lookup_existing_saved_session",
            side_effect=[None, existing],
        ), mock.patch(
            "src.interviewsense.services.interview_history.create_interview_session",
            side_effect=DuplicateRunError("unique constraint"),
        ):
            recovered = save_completed_hr_interview(
                hr_summary,
                run_id="race-run",
                user_id=self.user_a["user_id"],
                db_path=self.db_path,
            )
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered["session_id"], existing["session_id"])


class TestStreamlitAutoSaveIntegration(unittest.TestCase):
    """End-to-end AppTest verifying automatic saving and rerun idempotency in UI pages."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        clear_saved_run_registry()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "app_phase4.db"
        self._env_patcher = mock.patch.dict(
            os.environ, {DB_PATH_ENV_VAR: str(self.db_path)}
        )
        self._env_patcher.start()
        initialize_database(self.db_path)

        self.user = register_user(
            "Stream User", "stream@example.com", "StreamPass1", "StreamPass1", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_saved_run_registry()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def _login_app(self, at: AppTest) -> None:
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "login"
        at.run()
        at.text_input(key="login_email_input").set_value("stream@example.com")
        at.text_input(key="login_password_input").set_value("StreamPass1")
        next(btn for btn in at.button if btn.label == "Log In").click().run()
        self.assertTrue(at.session_state["auth_authenticated"])

    def test_hr_results_autosaves_once_across_reruns(self) -> None:
        questions, v_res, a_res, _ = _sample_hr_payload()
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login_app(at)

        at.session_state["current_questions"] = questions
        at.session_state["video_results"] = v_res
        at.session_state["audio_results"] = a_res
        at.session_state["question_index"] = len(questions)
        at.session_state["hr_run_id"] = "ui-hr-run-1"
        at.session_state["current_page"] = "results"
        at.run()
        self.assertEqual(len(at.exception), 0)

        # Simulate repeated Streamlit rerun on the results page
        at.run()
        self.assertEqual(len(at.exception), 0)

        sessions = get_interview_sessions(self.user["user_id"], db_path=self.db_path)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["interview_type"], "HR")
        self.assertEqual(sessions[0]["status"], "completed")
        self.assertEqual(len(get_session_answers(sessions[0]["session_id"], db_path=self.db_path)), 2)

    def test_technical_results_autosaves_once_across_reruns(self) -> None:
        questions, answers, eval_results, _ = _sample_technical_payload()
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login_app(at)

        at.session_state["technical_domain"] = "Database Management Systems (DBMS)"
        at.session_state["technical_skills"] = ["Transactions", "SQL"]
        at.session_state["technical_difficulty"] = "Intermediate"
        at.session_state["technical_questions"] = questions
        at.session_state["technical_answers"] = answers
        at.session_state["technical_evaluation_results"] = eval_results
        at.session_state["technical_overall_score"] = eval_results["overall_score"]
        at.session_state["technical_performance_level"] = eval_results["performance_level"]
        at.session_state["technical_evaluation_completed"] = True
        at.session_state["technical_session_id"] = "ui-tech-1"
        at.session_state["current_page"] = "technical_results"
        at.run()
        self.assertEqual(len(at.exception), 0)

        # Simulate repeated Streamlit rerun on the technical results page
        at.run()
        self.assertEqual(len(at.exception), 0)

        sessions = get_interview_sessions(self.user["user_id"], db_path=self.db_path)
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["interview_type"], "Technical")
        self.assertEqual(sessions[0]["status"], "completed")
        self.assertEqual(len(get_session_answers(sessions[0]["session_id"], db_path=self.db_path)), 2)

    def test_incomplete_hr_results_page_does_not_save_completed_record(self) -> None:
        questions, v_res, a_res, _ = _sample_hr_payload()
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login_app(at)

        at.session_state["current_questions"] = questions
        at.session_state["video_results"] = v_res[:1]
        at.session_state["audio_results"] = a_res[:1]
        at.session_state["question_index"] = 1  # Not finished!
        at.session_state["hr_run_id"] = "ui-hr-incomplete"
        at.session_state["current_page"] = "results"
        at.run()
        self.assertEqual(len(at.exception), 0)

        sessions = get_interview_sessions(self.user["user_id"], db_path=self.db_path)
        self.assertEqual(len(sessions), 0)


if __name__ == "__main__":
    unittest.main()
