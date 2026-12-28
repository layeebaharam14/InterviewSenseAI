"""Tests for strict camera & microphone permission gating (HR and Technical interviews)."""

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

from src.interviewsense.ui import media_permissions


class TestMediaPermissionGateUnit(unittest.TestCase):
    """Direct unit tests verifying the permission state machine and gating rules."""

    def _run_gate(
        self,
        *,
        mode: str,
        verified_key: str,
        component_payload: dict | None,
        hw_result: tuple[bool, bool] = (True, True),
        initial_state: dict | None = None,
    ) -> AppTest:
        def _app(mode_arg: str, vkey_arg: str, init_arg: dict):
            import streamlit as st
            from src.interviewsense.ui.media_permissions import render_permission_gate

            for k, v in init_arg.items():
                if k not in st.session_state:
                    st.session_state[k] = v
            if vkey_arg not in st.session_state:
                st.session_state[vkey_arg] = False

            allowed = render_permission_gate(
                mode=mode_arg,
                verified_key=vkey_arg,
                exit_page="mode_selection" if mode_arg == "hr" else "technical_setup",
                exit_label="← Back",
            )
            st.session_state["_gate_allowed"] = allowed
            if allowed:
                st.write("INTERVIEW_STARTED_MARKER")

        fake_result = {"result": component_payload} if component_payload is not None else {}
        with mock.patch.object(media_permissions, "_MEDIA_PERM_COMPONENT", return_value=fake_result), \
             mock.patch.object(media_permissions, "verify_python_hardware_access", return_value=hw_result), \
             mock.patch.object(media_permissions.time, "sleep", return_value=None):
            at = AppTest.from_function(_app, default_timeout=35, args=(mode, verified_key, initial_state or {}))
            at.run()
            return at

    def test_pending_blocks_hr_and_technical(self) -> None:
        for mode, vkey in (("hr", "hardware_verified"), ("technical", "technical_hardware_verified")):
            at = self._run_gate(mode=mode, verified_key=vkey, component_payload=None)
            self.assertEqual(len(at.exception), 0)
            self.assertFalse(at.session_state[vkey])
            self.assertFalse(at.session_state["_gate_allowed"])
            self.assertNotIn("INTERVIEW_STARTED_MARKER", [w.value for w in at.markdown])
            info_text = " ".join(i.value for i in at.info)
            self.assertIn("Waiting for your camera and microphone permissions", info_text)
            # Retry and Exit controls present; NO simulation bypass button
            keys = [b.key for b in at.button]
            self.assertIn(f"btn_retry_{mode}_hw", keys)
            self.assertIn(f"btn_exit_{mode}_hw", keys)
            self.assertNotIn("btn_sim_tech_hw", keys)

    def test_dismissed_stays_pending_and_blocks_start(self) -> None:
        payload = {
            "status": "pending",
            "video_ok": False,
            "audio_ok": False,
            "error_name": "PermissionDismissed",
            "message": "Permission prompt was dismissed or is still pending.",
        }
        at = self._run_gate(mode="hr", verified_key="hardware_verified", component_payload=payload)
        self.assertFalse(at.session_state["hardware_verified"])
        self.assertFalse(at.session_state["_gate_allowed"])
        self.assertEqual(at.session_state["_hr_perm_state"], "pending")
        self.assertIn("dismissed", " ".join(i.value for i in at.info).lower())

    def test_denied_microphone_blocks_and_names_microphone(self) -> None:
        payload = {
            "status": "denied",
            "video_ok": True,
            "audio_ok": False,
            "error_name": "NotAllowedError",
            "message": "Permission denied for microphone. Please enable access in your browser site settings and click Retry Access Check.",
        }
        at = self._run_gate(mode="technical", verified_key="technical_hardware_verified", component_payload=payload)
        self.assertFalse(at.session_state["technical_hardware_verified"])
        self.assertFalse(at.session_state["_gate_allowed"])
        self.assertEqual(at.session_state["_technical_perm_state"], "denied")
        err_text = " ".join(e.value for e in at.error).lower()
        self.assertIn("microphone", err_text)
        self.assertIn("denied", err_text)

    def test_denied_camera_blocks_and_names_camera(self) -> None:
        payload = {
            "status": "denied",
            "video_ok": False,
            "audio_ok": True,
            "error_name": "NotAllowedError",
            "message": "Permission denied for camera. Please enable access in your browser site settings and click Retry Access Check.",
        }
        at = self._run_gate(mode="hr", verified_key="hardware_verified", component_payload=payload)
        self.assertFalse(at.session_state["hardware_verified"])
        self.assertFalse(at.session_state["_gate_allowed"])
        err_text = " ".join(e.value for e in at.error).lower()
        self.assertIn("camera", err_text)
        self.assertIn("denied", err_text)

    def test_browser_granted_but_hardware_failure_blocks_start(self) -> None:
        granted = {"status": "granted", "video_ok": True, "audio_ok": True, "error_name": "", "message": ""}
        for hw, expected_word in (((False, True), "camera"), ((True, False), "microphone"), ((False, False), "camera and microphone")):
            at = self._run_gate(
                mode="hr",
                verified_key="hardware_verified",
                component_payload=granted,
                hw_result=hw,
            )
            self.assertFalse(at.session_state["hardware_verified"])
            self.assertFalse(at.session_state["_gate_allowed"])
            self.assertEqual(at.session_state["_hr_perm_state"], "unavailable")
            self.assertIn(expected_word, " ".join(e.value for e in at.error).lower())

    def test_granted_plus_hardware_ready_starts_interview_once(self) -> None:
        granted = {"status": "granted", "video_ok": True, "audio_ok": True, "error_name": "", "message": ""}
        for mode, vkey in (("hr", "hardware_verified"), ("technical", "technical_hardware_verified")):
            at = self._run_gate(
                mode=mode,
                verified_key=vkey,
                component_payload=granted,
                hw_result=(True, True),
            )
            self.assertTrue(at.session_state[vkey])
            # Once verified_key is True on the next rerun, gate allows startup cleanly.
            self.assertIn("INTERVIEW_STARTED_MARKER", [w.value for w in at.markdown])

    def test_retry_increments_attempt_and_resets_to_pending(self) -> None:
        denied = {
            "status": "denied",
            "video_ok": False,
            "audio_ok": False,
            "error_name": "NotAllowedError",
            "message": "Permission denied for camera and microphone.",
        }
        def _app():
            import streamlit as st
            from src.interviewsense.ui.media_permissions import render_permission_gate
            if "hardware_verified" not in st.session_state:
                st.session_state["hardware_verified"] = False
            render_permission_gate("hr", "hardware_verified", "mode_selection", exit_label="← Back")

        with mock.patch.object(media_permissions, "_MEDIA_PERM_COMPONENT", return_value={"result": denied}):
            at = AppTest.from_function(_app, default_timeout=15)
            at.run()
            self.assertEqual(at.session_state["_hr_perm_state"], "denied")
            prev_attempt = at.session_state["_hr_perm_attempt"]

        # Click Retry with component returning pending (no new decision yet)
        with mock.patch.object(media_permissions, "_MEDIA_PERM_COMPONENT", return_value={}):
            at.button(key="btn_retry_hr_hw").click().run()
            self.assertEqual(at.session_state["_hr_perm_state"], "pending")
            self.assertEqual(at.session_state["_hr_perm_attempt"], prev_attempt + 1)
            self.assertFalse(at.session_state["hardware_verified"])

    def test_hr_and_technical_pages_do_not_show_q1_or_speak_while_pending(self) -> None:
        from src.interviewsense.ui import hr_interview, technical_interview

        # HR page with pending permission
        def _hr_app():
            import streamlit as st
            from src.interviewsense.ui import hr_interview as _hr
            st.session_state.current_page = "interview"
            st.session_state.current_questions = ["Tell me about yourself", "Q2", "Q3", "Q4", "Q5"]
            st.session_state.question_index = 0
            st.session_state.hardware_verified = False
            st.session_state.question_spoken = False
            st.session_state.is_recording = False
            st.session_state.analysis_done = False
            _hr.render_interview_page()

        with mock.patch.object(media_permissions, "_MEDIA_PERM_COMPONENT", return_value={}), \
             mock.patch.object(hr_interview, "speak_question") as mock_speak:
            at_hr = AppTest.from_function(_hr_app, default_timeout=15)
            at_hr.run()
            self.assertEqual(len(at_hr.exception), 0)
            mock_speak.assert_not_called()
            self.assertFalse(at_hr.session_state["hardware_verified"])
            all_md = " ".join(m.value for m in at_hr.markdown)
            self.assertNotIn("Tell me about yourself", all_md)
            self.assertNotIn("Time Remaining:", all_md)

        # Technical page with pending permission
        def _tech_app():
            import streamlit as st
            from src.interviewsense.ui import technical_interview as _ti
            st.session_state.current_page = "technical_interview"
            st.session_state.technical_questions = [{"question": "Explain Python GIL?", "skill": "Python", "difficulty": "Medium"}]
            st.session_state.technical_question_index = 0
            st.session_state.technical_hardware_verified = False
            st.session_state.technical_answers = {}
            _ti.render_technical_interview_page()

        with mock.patch.object(media_permissions, "_MEDIA_PERM_COMPONENT", return_value={}), \
             mock.patch.object(technical_interview, "speak_question") as mock_tech_speak:
            at_tech = AppTest.from_function(_tech_app, default_timeout=15)
            at_tech.run()
            self.assertEqual(len(at_tech.exception), 0)
            mock_tech_speak.assert_not_called()
            self.assertFalse(at_tech.session_state["technical_hardware_verified"])
            all_md = " ".join(m.value for m in at_tech.markdown)
            self.assertNotIn("Explain Python GIL?", all_md)
            self.assertNotIn("Time Remaining:", all_md)

    def test_start_mock_interview_starts_with_unverified_permissions(self) -> None:
        src = (PROJECT_ROOT / "src" / "interviewsense" / "ui" / "mode_selection.py").read_text(encoding="utf-8")
        self.assertIn("st.session_state.hardware_verified = False", src)
        self.assertNotIn("st.session_state.hardware_verified = True", src)
        self.assertIn('reset_permission_state("hr")', src)

    def test_hr_interview_does_not_hardcode_hardware_verified_true(self) -> None:
        src = (PROJECT_ROOT / "src" / "interviewsense" / "ui" / "hr_interview.py").read_text(encoding="utf-8")
        self.assertNotIn("st.session_state.hardware_verified = True", src)
        self.assertIn("render_permission_gate(", src)


if __name__ == "__main__":
    unittest.main()
