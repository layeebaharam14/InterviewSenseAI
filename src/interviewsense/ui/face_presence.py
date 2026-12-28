"""Stable live face-presence warnings shared by active interview recording screens."""

from __future__ import annotations

import html

from src.interviewsense.analysis.video_analysis import count_faces_in_frame

MULTIPLE_FACES_WARNING = (
    "Multiple faces detected. Please ensure you are the only person in the camera frame."
)
NO_FACE_WARNING = (
    "Your face is not clearly visible. Please adjust your camera position."
)


class FacePresenceMonitor:
    """Confirm face-count changes only after several valid consecutive samples."""

    def __init__(self, confirmation_samples: int = 3) -> None:
        if confirmation_samples < 1:
            raise ValueError("confirmation_samples must be at least 1")
        self.confirmation_samples = confirmation_samples
        self.status: str | None = None
        self._candidate_status: str | None = None
        self._candidate_samples = 0
        self._rendered_status: str | None = None

    def observe(self, face_count: int | None) -> str | None:
        """Update the confirmed state from a valid count; None means detection unavailable."""
        if face_count is None:
            return self.status

        if face_count == 0:
            candidate_status = "no_face"
        elif face_count == 1:
            candidate_status = "single_face"
        elif face_count > 1:
            candidate_status = "multiple_faces"
        else:
            return self.status

        if candidate_status == self._candidate_status:
            self._candidate_samples += 1
        else:
            self._candidate_status = candidate_status
            self._candidate_samples = 1

        if self._candidate_samples >= self.confirmation_samples:
            self.status = candidate_status
        return self.status


def update_face_presence_warning(placeholder, monitor: FacePresenceMonitor, frame) -> None:
    """Sample a live frame and update its non-blocking warning banner when state changes."""
    status = monitor.observe(count_faces_in_frame(frame))
    if status == monitor._rendered_status:
        return
    monitor._rendered_status = status

    if status == "multiple_faces":
        message = MULTIPLE_FACES_WARNING
        color = "#facc15"
        border_color = "rgba(250, 204, 21, 0.48)"
        background = "rgba(120, 53, 15, 0.34)"
    elif status == "no_face":
        message = NO_FACE_WARNING
        color = "#f87171"
        border_color = "rgba(248, 113, 113, 0.48)"
        background = "rgba(127, 29, 29, 0.34)"
    else:
        placeholder.empty()
        return

    placeholder.markdown(
        f"""
<div role="status" aria-live="polite" style="
    box-sizing: border-box;
    width: 100%;
    max-width: 640px;
    margin: 0 auto 8px;
    padding: 9px 14px;
    border: 1px solid {border_color};
    border-radius: 10px;
    background: {background};
    color: {color};
    font-size: 0.9rem;
    font-weight: 650;
    line-height: 1.4;
    text-align: center;
">
    {html.escape(message)}
</div>
""",
        unsafe_allow_html=True,
    )
