"""
test_hr_analysis_upgrades.py — InterviewSense AI
Focused regression tests for upgraded HR audio analysis, repetition detection,
content-aware HR feedback, multi-frame phase3 visual surfacing, dark HR results UI,
upgraded PDF generation, and enriched SQLite persistence.
"""

import os
import sys
import tempfile
import unittest

import pymupdf as fitz

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.interviewsense.analysis.audio_analysis import (
    analyze_audio_behavior,
    detect_repetitions,
)
from src.interviewsense.core.insights import (
    evaluate_mock_question,
    generate_mock_interview_summary,
)
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.database import (
    add_user,
    get_interview_sessions,
    get_session_answers,
    initialize_database,
)
from src.interviewsense.reports.hr_report_pdf import generate_hr_pdf_report
from src.interviewsense.services.interview_history import (
    build_hr_answer_feedback,
    build_hr_feedback_summary,
    save_completed_hr_interview,
)


class TestHRAnalysisUpgrades(unittest.TestCase):
    def test_detect_repetitions_consecutive_and_stopwords(self):
        text = (
            "Actually, actually I worked on the project and the project is the best. "
            "I think I think the backend service scaled well."
        )
        res = detect_repetitions(text)
        consec_tokens = [item["token"] for item in res["consecutive_repetitions"]]
        self.assertIn("actually", consec_tokens)
        self.assertIn("i think", consec_tokens)
        # Ordinary grammatical stopwords must NOT be flagged as repeated content words
        for sw in ("the", "and", "is"):
            self.assertNotIn(sw, res["repeated_words"])
        self.assertGreater(res["total_repetitions"], 0)
        self.assertTrue(any("back-to-back" in msg.lower() for msg in res["feedback"]))

    def test_detect_repetitions_repeated_content_words_and_openings(self):
        text = (
            "I built a robust database pipeline for analytics. "
            "I built a migration workflow for the database schema. "
            "I built automated database checks for every release."
        )
        res = detect_repetitions(text)
        self.assertIn("database", res["repeated_words"])
        self.assertEqual(res["repeated_words"]["database"], 3)
        self.assertIn("i built", res["repeated_openings"])
        self.assertTrue(len(res["feedback"]) > 0)

    def test_analyze_audio_behavior_enriched_fields(self):
        # Spoken answer with repetition
        ans = (
            "Um, actually, actually I built a Python API during my final year project. "
            "It improved response speed by forty percent and reduced errors across the team."
        )
        a_res = analyze_audio_behavior(ans, 20, audio_failed=False)
        self.assertTrue(a_res["audio_available"])
        self.assertTrue(a_res["meaningful"])
        self.assertEqual(a_res["duration_seconds"], 20.0)
        self.assertIn(a_res["answer_length_status"], ("brief", "balanced", "too_short", "long"))
        self.assertIn("repetitions", a_res)
        self.assertIn("audio_feedback", a_res)
        self.assertGreaterEqual(a_res["filler_words"], 1)
        self.assertGreater(a_res["repetitions"]["total_repetitions"], 0)

        # Silence vs hardware failure must stay distinct
        silent = analyze_audio_behavior("No speech detected.", 15, audio_failed=False)
        self.assertTrue(silent["audio_available"])
        self.assertFalse(silent["meaningful"])
        self.assertEqual(silent["answer_length_status"], "empty")

        failed = analyze_audio_behavior("", 15, audio_failed=True)
        self.assertFalse(failed["audio_available"])
        self.assertFalse(failed["meaningful"])
        self.assertEqual(failed["answer_length_status"], "unavailable")

    def test_distinct_per_question_content_and_visual_phase3_surfacing(self):
        q1 = "Tell me about yourself"
        q2 = "What are your strengths?"
        q3 = "Describe a challenge you faced and how you handled it."

        # Q1: Strong relevant intro + real phase3_summary
        a1 = analyze_audio_behavior(
            "I am a computer science graduate pursuing software engineering. I have built Python and SQL "
            "projects including a real-time analytics dashboard, which improved reporting speed by 30 percent.",
            28,
        )
        v1 = {
            "face_detected": True,
            "eye_contact": "good",
            "movement": "low",
            "face_position": "centered",
            "gaze_direction": "Camera / Center",
            "posture": "Upright",
            "phase3_summary": {
                "total_frames": 24,
                "face_frames": 22,
                "face_visibility_pct": 91.7,
                "face_centering_pct": 88.0,
                "gaze_summary": {"approx_camera_facing_pct": 79.0},
                "head_pose_summary": {"forward_facing_pct": 85.0, "yaw_std": 2.4, "movement_level": "Low / Stable"},
                "posture_summary": {"upper_body_visible": True, "dominant_posture": "Upright and well-aligned", "average_shoulder_tilt_deg": 2.1},
            },
        }
        # Q2: Very brief answer
        a2 = analyze_audio_behavior("Teamwork.", 20)
        v2 = {"face_detected": True, "eye_contact": "good", "movement": "low"}
        # Q3: Unanswered silence, no face
        a3 = analyze_audio_behavior("No speech detected.", 20)
        v3 = {"face_detected": False, "eye_contact": "unavailable", "movement": "unavailable"}

        ev1 = evaluate_mock_question(q1, v1, a1)
        ev2 = evaluate_mock_question(q2, v2, a2)
        ev3 = evaluate_mock_question(q3, v3, a3)

        # Real phase3 metrics surfaced cleanly
        self.assertEqual(ev1["total_frames"], 24)
        self.assertEqual(ev1["face_frames"], 22)
        self.assertAlmostEqual(ev1["face_presence_pct"], 91.7, places=1)
        self.assertAlmostEqual(ev1["approx_camera_facing_pct"], 79.0, places=1)
        self.assertEqual(ev1["movement_level"], "Low / Stable")
        self.assertTrue(ev1["upper_body_visible"])
        self.assertAlmostEqual(ev1["shoulder_tilt_deg"], 2.1, places=1)

        # Distinct scores & feedback per question quality
        self.assertIsNotNone(ev1["answer_quality_score"])
        self.assertGreater(ev1["answer_quality_score"], ev2["answer_quality_score"])
        self.assertIsNone(ev3["answer_quality_score"])
        self.assertEqual(ev3["audio_status"], "silent")
        self.assertTrue(any("No speech" in item for item in ev3["what_to_improve"]))
        self.assertNotIn("Strong", " ".join(ev3["what_went_well"]))

        # Summary aggregates accurately
        summary = generate_mock_interview_summary(
            questions=[q1, q2, q3],
            video_results=[v1, v2, v3],
            audio_results=[a1, a2, a3],
            candidate_name="Jordan Patel",
        )
        self.assertEqual(summary["answered_count"], 2)
        self.assertEqual(summary["unanswered_count"], 1)
        self.assertIsNotNone(summary["answer_quality_score"])
        self.assertIsNotNone(summary["visual_indicator_score"])
        self.assertTrue(len(summary["observations"]) > 0)
        self.assertTrue(len(summary["limitations"]) >= 4)

    def test_pdf_contains_real_metrics_and_no_reference_sample_data(self):
        questions = [
            "Tell me about yourself",
            "What are your strengths?",
        ]
        ans1 = (
            "Actually, actually my name is Avery Rao and I designed a distributed task scheduler "
            "using Python and Redis. It reduced queue latency by 42 percent in production testing."
        )
        ans2 = "No speech detected."
        a_list = [analyze_audio_behavior(ans1, 24), analyze_audio_behavior(ans2, 20)]
        v_list = [
            {
                "face_detected": True,
                "eye_contact": "good",
                "movement": "low",
                "phase3_summary": {
                    "total_frames": 18,
                    "face_frames": 16,
                    "face_visibility_pct": 88.9,
                    "gaze_summary": {"approx_camera_facing_pct": 74.0},
                    "head_pose_summary": {"forward_facing_pct": 80.0, "movement_level": "Low / Stable"},
                    "posture_summary": {"upper_body_visible": True, "dominant_posture": "Upright and well-aligned", "average_shoulder_tilt_deg": 1.8},
                },
            },
            {"face_detected": False, "eye_contact": "unavailable", "movement": "unavailable"},
        ]
        summary = generate_mock_interview_summary(
            questions=questions,
            video_results=v_list,
            audio_results=a_list,
            candidate_name="Avery Rao",
        )
        pdf_bytes = generate_hr_pdf_report(summary)
        self.assertGreater(len(pdf_bytes), 3000)

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        full_text = "\n".join(p.get_text() for p in doc)
        doc.close()

        # Real data present
        self.assertIn("Avery Rao", full_text)
        self.assertIn("distributed task scheduler", full_text)
        self.assertIn("Answer Quality", full_text)
        self.assertIn("Visual Indicators", full_text)
        self.assertIn("OBSERVATIONS", full_text)
        self.assertIn("actually", full_text.lower())
        self.assertIn("16/18 frames", full_text)
        self.assertIn("EVALUATION LIMITATIONS & METHODOLOGY", full_text)
        self.assertIn("Page 1 of", full_text)

        # Zero copied fake values from design reference
        self.assertNotIn("Layeeba Haram", full_text)
        self.assertNotIn("132 WPM", full_text)

    def test_db_persistence_saves_enriched_hr_feedback_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_hr_upgrade.db")
            initialize_database(db_path)
            user = add_user("Test Candidate", "candidate@example.com", "hashed_pw_placeholder", db_path=db_path)
            uid = user["user_id"]

            q1 = "Tell me about yourself"
            a1 = analyze_audio_behavior(
                "Actually, actually I am a backend developer building Python APIs with SQLite and Redis, "
                "cutting query latency by 35 percent during our campus hackathon.",
                22,
            )
            v1 = {
                "face_detected": True,
                "eye_contact": "good",
                "movement": "low",
                "phase3_summary": {
                    "total_frames": 10,
                    "face_frames": 9,
                    "face_visibility_pct": 90.0,
                    "gaze_summary": {"approx_camera_facing_pct": 75.0},
                    "head_pose_summary": {"movement_level": "Low / Stable"},
                    "posture_summary": {"upper_body_visible": True, "dominant_posture": "Upright"},
                },
            }
            summary = generate_mock_interview_summary(
                questions=[q1], video_results=[v1], audio_results=[a1], candidate_name="Test Candidate"
            )
            s_text = build_hr_feedback_summary(summary)
            a_text = build_hr_answer_feedback(summary["question_evaluations"][0])
            self.assertIn("Answer Quality:", s_text)
            self.assertIn("Visual Indicators:", s_text)
            self.assertIn("Observations:", s_text)
            self.assertIn("Repetitions:", a_text)
            self.assertIn("face visibility 90%", a_text)
            self.assertIn("camera-facing 75%", a_text)

            saved1 = save_completed_hr_interview(summary, run_id="hr-run-xyz", user_id=uid, db_path=db_path)
            saved2 = save_completed_hr_interview(summary, run_id="hr-run-xyz", user_id=uid, db_path=db_path)
            self.assertIsNotNone(saved1)
            self.assertEqual(saved1["session_id"], saved2["session_id"])

            sessions = get_interview_sessions(uid, db_path=db_path)
            self.assertEqual(len(sessions), 1)
            self.assertIn("Answer Quality:", sessions[0]["feedback_summary"])

            answers = get_session_answers(saved1["session_id"], user_id=uid, db_path=db_path)
            self.assertEqual(len(answers), 1)
            self.assertIn("Repetitions:", answers[0]["feedback"])


if __name__ == "__main__":
    unittest.main()
