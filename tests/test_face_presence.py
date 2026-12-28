"""Tests for live face-count detection and stable interview warnings."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

from src.interviewsense.analysis import video_analysis
from src.interviewsense.core.insights import evaluate_mock_question
from src.interviewsense.ui.face_presence import (
    MULTIPLE_FACES_WARNING,
    NO_FACE_WARNING,
    FacePresenceMonitor,
    update_face_presence_warning,
)


class TestFacePresenceMonitor(unittest.TestCase):
    def test_single_face_stays_quiet_and_clears_confirmed_warnings(self) -> None:
        monitor = FacePresenceMonitor()
        self.assertIsNone(monitor.observe(1))
        self.assertIsNone(monitor.observe(1))
        self.assertEqual(monitor.observe(1), "single_face")

        for _ in range(3):
            monitor.observe(2)
        self.assertEqual(monitor.status, "multiple_faces")

        for _ in range(3):
            monitor.observe(1)
        self.assertEqual(monitor.status, "single_face")

    def test_multiple_faces_require_three_consecutive_samples(self) -> None:
        monitor = FacePresenceMonitor()
        for count in (1, 2, 2):
            monitor.observe(count)
        self.assertIsNone(monitor.status)

        self.assertEqual(monitor.observe(2), "multiple_faces")

    def test_no_face_warning_requires_confirmation_and_recovers(self) -> None:
        monitor = FacePresenceMonitor()
        self.assertIsNone(monitor.observe(0))
        self.assertIsNone(monitor.observe(0))
        self.assertEqual(monitor.observe(0), "no_face")

        for _ in range(3):
            monitor.observe(1)
        self.assertEqual(monitor.status, "single_face")

    def test_temporary_unknown_or_conflicting_samples_do_not_trigger_alerts(self) -> None:
        monitor = FacePresenceMonitor()
        for count in (1, 1, 1):
            monitor.observe(count)
        self.assertEqual(monitor.status, "single_face")

        for count in (2, None, 1, 2, 1):
            monitor.observe(count)
        self.assertEqual(monitor.status, "single_face")

    def test_shared_detector_returns_count_and_treats_invalid_frames_as_unknown(self) -> None:
        frame = np.zeros((20, 20, 3), dtype=np.uint8)
        with mock.patch.object(video_analysis.face_detection, "process") as process:
            for count in (0, 1, 2):
                process.return_value = SimpleNamespace(detections=[object()] * count)
                self.assertEqual(video_analysis.count_faces_in_frame(frame), count)

            self.assertIsNone(video_analysis.count_faces_in_frame(None))
            self.assertEqual(process.call_count, 3)

    def test_warning_banner_uses_required_text_colors_and_clears_on_recovery(self) -> None:
        placeholder = mock.Mock()
        monitor = FacePresenceMonitor()
        frame = np.zeros((20, 20, 3), dtype=np.uint8)

        with mock.patch(
            "src.interviewsense.ui.face_presence.count_faces_in_frame",
            side_effect=(2, 2, 2, 0, 0, 0, 1, 1, 1),
        ):
            for _ in range(3):
                update_face_presence_warning(placeholder, monitor, frame)
            multi_markup = placeholder.markdown.call_args.args[0]
            self.assertIn(MULTIPLE_FACES_WARNING, multi_markup)
            self.assertIn("#facc15", multi_markup)

            for _ in range(3):
                update_face_presence_warning(placeholder, monitor, frame)
            no_face_markup = placeholder.markdown.call_args.args[0]
            self.assertIn(NO_FACE_WARNING, no_face_markup)
            self.assertIn("#f87171", no_face_markup)

            for _ in range(3):
                update_face_presence_warning(placeholder, monitor, frame)
            placeholder.empty.assert_called_once()

    def test_hr_question_feedback_records_multiple_face_observation_without_score_change(self) -> None:
        result = evaluate_mock_question(
            "Tell me about a challenge you solved.",
            {
                "face_detected": True,
                "phase3_summary": {"multiple_face_occurrences": 2},
            },
            {"audio_available": False},
        )
        self.assertIn(
            "Multiple faces were detected in 2 captured frame(s).",
            result["observations"],
        )


if __name__ == "__main__":
    unittest.main()
