"""Automated tests for Phase 5 – Personal Progress Dashboard.

All tests use isolated temporary SQLite databases via
``tempfile.TemporaryDirectory`` and ``INTERVIEWSENSE_DB_PATH``.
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

from src.interviewsense.auth import (
    clear_all_server_sessions,
    enforce_authentication,
    register_user,
)
from src.interviewsense.database import (
    DB_PATH_ENV_VAR,
    create_interview_session,
    initialize_database,
    save_interview_answer,
)
from src.interviewsense.services.interview_history import clear_saved_run_registry
from src.interviewsense.services.progress_dashboard import (
    build_chart_data,
    build_progress_dashboard_data,
    calculate_attempt_comparison,
    calculate_overall_statistics,
    calculate_type_comparison,
    extract_feedback_themes,
    get_completed_user_sessions,
    get_owned_interview_details,
)


class TestProgressDashboardService(unittest.TestCase):
    """Tests for Phase 5 calculations, filtering, isolation, charts, and insights."""

    def setUp(self) -> None:
        clear_saved_run_registry()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "phase5_test.db"
        initialize_database(self.db_path)

        self.user_a = register_user(
            "Alice Dash", "alice.dash@example.com", "AlicePass1", "AlicePass1", db_path=self.db_path
        ).user
        self.user_b = register_user(
            "Bob Dash", "bob.dash@example.com", "BobPass2", "BobPass2", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        clear_saved_run_registry()
        self._tmp_dir.cleanup()

    def _seed_user_a_history(self) -> dict[str, dict]:
        # Chronological completed HR & Technical sessions
        hr1 = create_interview_session(
            self.user_a["user_id"],
            "HR",
            interview_date="2026-12-01T10:00:00Z",
            status="completed",
            total_score=70.0,
            feedback_summary="Verdict: Needs Improvement",
            db_path=self.db_path,
        )
        save_interview_answer(
            hr1["session_id"],
            "Tell me about yourself",
            "I am a backend developer.",
            score=None,
            feedback=(
                "Audio Status: transcribed | Video Status: detected\n"
                "What Went Well: Maintained consistent forward eye contact\n"
                "What to Improve: Reduce filler words"
            ),
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )

        tech1 = create_interview_session(
            self.user_a["user_id"],
            "Technical",
            interview_date="2026-12-05T10:00:00Z",
            status="completed",
            total_score=80.0,
            feedback_summary="Domain: DBMS\nPerformance Level: Very Good",
            db_path=self.db_path,
        )
        save_interview_answer(
            tech1["session_id"],
            "Explain ACID properties.",
            "Atomicity, Consistency, Isolation, Durability.",
            score=80.0,
            feedback=(
                "Evaluation: Very good response.\n"
                "What Went Well: Maintained consistent forward eye contact\n"
                "Areas to Improve: Reduce filler words"
            ),
            user_id=self.user_a["user_id"],
            db_path=self.db_path,
        )

        hr2 = create_interview_session(
            self.user_a["user_id"],
            "HR",
            interview_date="2026-12-10T10:00:00Z",
            status="completed",
            total_score=90.0,
            feedback_summary="Verdict: Ready",
            db_path=self.db_path,
        )

        tech2 = create_interview_session(
            self.user_a["user_id"],
            "Technical",
            interview_date="2026-12-12T10:00:00Z",
            status="completed",
            total_score=None,  # NULL score must be excluded from averages!
            feedback_summary="Domain: OS\nPerformance Level: Pending",
            db_path=self.db_path,
        )

        # Incomplete and cancelled sessions MUST be excluded
        create_interview_session(
            self.user_a["user_id"],
            "HR",
            interview_date="2026-12-15T10:00:00Z",
            status="in_progress",
            total_score=10.0,
            db_path=self.db_path,
        )
        create_interview_session(
            self.user_a["user_id"],
            "Technical",
            interview_date="2026-12-16T10:00:00Z",
            status="cancelled",
            total_score=5.0,
            db_path=self.db_path,
        )

        # User B session must NEVER leak into User A's dashboard
        bob_s = create_interview_session(
            self.user_b["user_id"],
            "Technical",
            interview_date="2026-12-20T10:00:00Z",
            status="completed",
            total_score=99.0,
            feedback_summary="Bob private session",
            db_path=self.db_path,
        )

        return {"hr1": hr1, "tech1": tech1, "hr2": hr2, "tech2": tech2, "bob": bob_s}

    def test_1_empty_history_for_new_user(self) -> None:
        data = build_progress_dashboard_data(
            user_id=self.user_b["user_id"], db_path=self.db_path
        )
        self.assertFalse(data["has_history"])
        self.assertEqual(data["overall_stats"]["total_completed"], 0)
        self.assertEqual(data["overall_stats"]["hr_count"], 0)
        self.assertEqual(data["overall_stats"]["technical_count"], 0)
        self.assertIsNone(data["overall_stats"]["average_score"])
        self.assertIsNone(data["overall_stats"]["best_score"])
        self.assertIsNone(data["overall_stats"]["latest_score"])
        self.assertFalse(data["type_comparison"]["can_compare"])
        self.assertFalse(data["attempt_comparisons"]["overall"]["has_comparison"])
        self.assertEqual(data["chart_data"]["overall_trend"], [])
        self.assertEqual(data["insights"]["observations"], [])
        self.assertEqual(data["insights"]["recommendations"], [])

    def test_2_to_14_statistics_comparisons_nulls_and_status_filtering(self) -> None:
        seeded = self._seed_user_a_history()
        data = build_progress_dashboard_data(
            user_id=self.user_a["user_id"], db_path=self.db_path
        )
        stats = data["overall_stats"]

        # Counts exclude in_progress & cancelled (only 4 completed: 2 HR, 2 Technical)
        self.assertEqual(stats["total_completed"], 4)
        self.assertEqual(stats["hr_count"], 2)
        self.assertEqual(stats["technical_count"], 2)
        self.assertEqual(stats["scored_count"], 3)  # NULL score on tech2 excluded

        # Average over [70, 80, 90] = 80.0 (NULL excluded, NOT treated as 0!)
        self.assertEqual(stats["average_score"], 80.0)
        self.assertEqual(stats["best_score"], 90.0)
        # Most recent completed session is tech2 (NULL score)
        self.assertEqual(stats["latest_session_id"], seeded["tech2"]["session_id"])
        self.assertIsNone(stats["latest_score"])

        # HR & Technical comparisons
        tc = data["type_comparison"]
        self.assertTrue(tc["can_compare"])
        self.assertEqual(tc["HR"]["average_score"], 80.0)
        self.assertEqual(tc["HR"]["best_score"], 90.0)
        self.assertEqual(tc["Technical"]["average_score"], 80.0)
        self.assertEqual(tc["Technical"]["best_score"], 80.0)
        self.assertEqual(tc["higher_average_type"], "tie")

        # Previous-attempt comparison (overall compares hr2=90 vs tech1=80 -> +10.0)
        ov_comp = data["attempt_comparisons"]["overall"]
        self.assertTrue(ov_comp["has_comparison"])
        self.assertEqual(ov_comp["previous_score"], 80.0)
        self.assertEqual(ov_comp["latest_score"], 90.0)
        self.assertEqual(ov_comp["score_difference"], 10.0)
        self.assertEqual(ov_comp["trend"], "improved")

        # HR comparison: hr2=90 vs hr1=70 -> +20.0
        hr_comp = data["attempt_comparisons"]["HR"]
        self.assertTrue(hr_comp["has_comparison"])
        self.assertEqual(hr_comp["score_difference"], 20.0)

        # Technical has only 1 scored attempt (tech2 is NULL) -> insufficient_data
        tech_comp = data["attempt_comparisons"]["Technical"]
        self.assertFalse(tech_comp["has_comparison"])
        self.assertEqual(tech_comp["trend"], "insufficient_data")

    def test_15_and_16_user_isolation_and_ownership_verification(self) -> None:
        seeded = self._seed_user_a_history()

        alice_sessions = get_completed_user_sessions(
            user_id=self.user_a["user_id"], db_path=self.db_path
        )
        bob_sessions = get_completed_user_sessions(
            user_id=self.user_b["user_id"], db_path=self.db_path
        )
        self.assertNotIn(seeded["bob"]["session_id"], [s["session_id"] for s in alice_sessions])
        self.assertEqual([s["session_id"] for s in bob_sessions], [seeded["bob"]["session_id"]])

        # Cross-user detail access must be denied
        self.assertIsNone(
            get_owned_interview_details(
                seeded["bob"]["session_id"], user_id=self.user_a["user_id"], db_path=self.db_path
            )
        )
        self.assertIsNone(
            get_owned_interview_details(
                seeded["hr1"]["session_id"], user_id=self.user_b["user_id"], db_path=self.db_path
            )
        )
        # Owner can read full details + answers
        own_details = get_owned_interview_details(
            seeded["hr1"]["session_id"], user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertIsNotNone(own_details)
        self.assertEqual(len(own_details["answers"]), 1)

    def test_17_to_19_graph_data_dedup_and_insights(self) -> None:
        self._seed_user_a_history()
        sessions = get_completed_user_sessions(
            user_id=self.user_a["user_id"], db_path=self.db_path
        )
        # Passing duplicate session dicts must not double-count
        dup_stats = calculate_overall_statistics(sessions + sessions)
        self.assertEqual(dup_stats["total_completed"], 4)

        charts = build_chart_data(sessions)
        self.assertEqual([r["total_score"] for r in charts["overall_trend"]], [70.0, 80.0, 90.0])
        self.assertEqual([r["total_score"] for r in charts["hr_trend"]], [70.0, 90.0])
        self.assertEqual([r["total_score"] for r in charts["technical_trend"]], [80.0])

        themes = extract_feedback_themes(
            sessions, user_id=self.user_a["user_id"], db_path=self.db_path
        )
        self.assertEqual(themes["strengths"][0]["count"], 2)
        self.assertEqual(themes["improvements"][0]["text"], "Reduce filler words")
        self.assertEqual(themes["improvements"][0]["count"], 2)

        data = build_progress_dashboard_data(
            user_id=self.user_a["user_id"], db_path=self.db_path
        )
        obs_joined = " ".join(data["insights"]["observations"])
        rec_joined = " ".join(data["insights"]["recommendations"])
        self.assertIn("improved by +10.0 points", obs_joined)
        self.assertIn("upward trend", obs_joined)
        self.assertIn("Reduce filler words", obs_joined)
        self.assertIn("Reduce filler words", rec_joined)

    def test_single_type_comparison_insufficient_data(self) -> None:
        create_interview_session(
            self.user_b["user_id"],
            "HR",
            interview_date="2026-12-01T10:00:00Z",
            status="completed",
            total_score=75.0,
            db_path=self.db_path,
        )
        data = build_progress_dashboard_data(
            user_id=self.user_b["user_id"], db_path=self.db_path
        )
        self.assertFalse(data["type_comparison"]["can_compare"])
        self.assertIsNone(data["type_comparison"]["Technical"]["average_score"])
        self.assertIn("0 Technical interviews", " ".join(data["insights"]["observations"]))


class TestProgressDashboardUI(unittest.TestCase):
    """End-to-end AppTest verifying dashboard auth gating, empty state, and populated rendering."""

    def setUp(self) -> None:
        clear_all_server_sessions()
        clear_saved_run_registry()
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "app_phase5.db"
        self._env_patcher = mock.patch.dict(
            os.environ, {DB_PATH_ENV_VAR: str(self.db_path)}
        )
        self._env_patcher.start()
        initialize_database(self.db_path)

        self.user = register_user(
            "Dash User", "dash@example.com", "DashPass12", "DashPass12", db_path=self.db_path
        ).user

    def tearDown(self) -> None:
        self._env_patcher.stop()
        clear_saved_run_registry()
        clear_all_server_sessions()
        self._tmp_dir.cleanup()

    def _login(self, at: AppTest) -> None:
        at.session_state["splash_shown"] = True
        at.session_state["current_page"] = "login"
        at.run()
        at.text_input(key="login_email_input").set_value("dash@example.com")
        at.text_input(key="login_password_input").set_value("DashPass12")
        next(btn for btn in at.button if btn.label == "Log In").click().run()
        self.assertTrue(at.session_state["auth_authenticated"])

    def test_dashboard_blocked_when_unauthenticated(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        at.session_state["current_page"] = "progress_dashboard"
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "login")

    def test_dashboard_empty_and_populated_render_without_errors(self) -> None:
        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login(at)

        # Navigate from Landing via Personal Progress Dashboard button
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.session_state["current_page"], "progress_dashboard")
        self.assertIn("pd_empty_start", [b.key for b in at.button])

        # Seed real HR + Technical completed sessions and rerun dashboard
        s1 = create_interview_session(
            self.user["user_id"],
            "HR",
            interview_date="2026-12-01T10:00:00Z",
            status="completed",
            total_score=74.0,
            feedback_summary="Verdict: Needs Improvement",
            db_path=self.db_path,
        )
        save_interview_answer(
            s1["session_id"],
            "Tell me about yourself",
            "I build web apps.",
            score=None,
            feedback="What Went Well: Clear tone\nWhat to Improve: Reduce filler words",
            user_id=self.user["user_id"],
            db_path=self.db_path,
        )
        create_interview_session(
            self.user["user_id"],
            "Technical",
            interview_date="2026-12-10T10:00:00Z",
            status="completed",
            total_score=86.0,
            feedback_summary="Domain: DBMS\nPerformance Level: Very Good",
            db_path=self.db_path,
        )

        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertTrue(len(at.dataframe) >= 1)
        self.assertTrue(len(at.selectbox) >= 1)

    def test_graphs_hidden_by_default_toggle_refresh_and_history_limit(self) -> None:
        # Seed 5 completed interviews (newest first: Dec 20, Dec 15, Dec 10, Dec 05, Dec 01)
        for idx, (itype, dt, sc, fb) in enumerate(
            [
                ("HR", "2026-12-01T10:00:00Z", 62.0, "Oldest entry 1"),
                ("Technical", "2026-12-05T10:00:00Z", 68.0, "Older entry 2"),
                ("HR", "2026-12-10T10:00:00Z", 74.0, "Recent entry 3"),
                ("Technical", "2026-12-15T10:00:00Z", 80.0, "Recent entry 4"),
                ("HR", "2026-12-20T10:00:00Z", 86.0, "Newest entry 5"),
            ]
        ):
            create_interview_session(
                self.user["user_id"], itype, interview_date=dt,
                status="completed", total_score=sc, feedback_summary=fb, db_path=self.db_path,
            )

        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login(at)
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(len(at.exception), 0)

        # 1. Neither graph visible by default
        md0 = " ".join(m.value for m in at.markdown)
        self.assertIsNone(at.session_state["pd_active_graph"])
        self.assertNotIn("pd-box-title\">Your Performance Over Time", md0)
        self.assertNotIn("pd-box-title\">HR vs Technical Performance", md0)

        # 2. Recent Interview Activity shows ONLY latest 3 initially
        self.assertIn("Recent Interview Activity", md0)
        self.assertIn("Newest entry 5", md0)
        self.assertIn("Recent entry 4", md0)
        self.assertIn("Recent entry 3", md0)
        self.assertNotIn("Older entry 2", md0)
        self.assertNotIn("Oldest entry 1", md0)

        # 3. Clicking Performance Over Time shows ONLY that graph
        at.button(key="pd_btn_graph_over_time").click().run()
        md1 = " ".join(m.value for m in at.markdown)
        self.assertEqual(at.session_state["pd_active_graph"], "over_time")
        self.assertIn("pd-box-title\">Your Performance Over Time", md1)
        self.assertNotIn("pd-box-title\">HR vs Technical Performance", md1)

        # 4. Clicking HR vs Technical switches cleanly (never both!)
        at.button(key="pd_btn_graph_comparison").click().run()
        md2 = " ".join(m.value for m in at.markdown)
        self.assertEqual(at.session_state["pd_active_graph"], "comparison")
        self.assertIn("pd-box-title\">HR vs Technical Performance", md2)
        self.assertNotIn("pd-box-title\">Your Performance Over Time", md2)

        # 5. View All History shows ALL 5 completed records including oldest
        at.button(key="pd_toggle_all_history").click().run()
        md3 = " ".join(m.value for m in at.markdown)
        self.assertTrue(at.session_state["pd_show_all_history"])
        self.assertIn("Older entry 2", md3)
        self.assertIn("Oldest entry 1", md3)

        # 6. Insert a NEW Technical interview & click Refresh Data (no duplicates!)
        create_interview_session(
            self.user["user_id"], "Technical", interview_date="2026-12-26T10:00:00Z",
            status="completed", total_score=94.0, feedback_summary="Brand new live interview", db_path=self.db_path,
        )
        at.button(key="pd_refresh_data").click().run()
        md4 = " ".join(m.value for m in at.markdown)
        self.assertIn("Brand new live interview", md4)
        self.assertEqual(
            len(get_completed_user_sessions(user_id=self.user["user_id"], db_path=self.db_path)),
            6,
        )
        # Toggle back to Latest 3
        at.button(key="pd_toggle_all_history").click().run()
        self.assertFalse(at.session_state["pd_show_all_history"])

    def test_personalised_insights_single_panel_toggle(self) -> None:
        create_interview_session(
            self.user["user_id"], "HR", interview_date="2026-12-01T10:00:00Z",
            status="completed", total_score=70.0, feedback_summary="Verdict: Needs Improvement", db_path=self.db_path,
        )
        create_interview_session(
            self.user["user_id"], "Technical", interview_date="2026-12-05T10:00:00Z",
            status="completed", total_score=86.0, feedback_summary="Domain: Python", db_path=self.db_path,
        )

        at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=20)
        self._login(at)
        at.button(key="btn_open_progress_dashboard").click().run()
        self.assertEqual(len(at.exception), 0)

        # Default: Observations panel ONLY
        md_obs = " ".join(m.value for m in at.markdown)
        self.assertEqual(at.session_state["pd_active_insight_tab"], "observations")
        self.assertIn('data-insight-panel="observations"', md_obs)
        self.assertNotIn('data-insight-panel="recommendations"', md_obs)

        # Switch to Recommendations panel ONLY
        at.button(key="pd_btn_insight_recommendations").click().run()
        self.assertEqual(len(at.exception), 0)
        md_rec = " ".join(m.value for m in at.markdown)
        self.assertEqual(at.session_state["pd_active_insight_tab"], "recommendations")
        self.assertIn('data-insight-panel="recommendations"', md_rec)
        self.assertNotIn('data-insight-panel="observations"', md_rec)

        # Switch back to Observations panel ONLY
        at.button(key="pd_btn_insight_observations").click().run()
        self.assertEqual(len(at.exception), 0)
        md_back = " ".join(m.value for m in at.markdown)
        self.assertEqual(at.session_state["pd_active_insight_tab"], "observations")
        self.assertIn('data-insight-panel="observations"', md_back)
        self.assertNotIn('data-insight-panel="recommendations"', md_back)


if __name__ == "__main__":
    unittest.main()
