"""
hr_results.py — InterviewSense AI
Mock HR Interview Results Page & Performance Dashboard.
Presents structured dark navy/cyan glassmorphism behavioral, speech, repetition, and visual
analytics derived strictly from actual session recordings and frames, plus PDF export.
"""

import html
import uuid
from datetime import datetime
from typing import Any, Dict, List

import streamlit as st

from src.interviewsense.core.insights import (
    evaluate_mock_question,
    generate_feedback,
    generate_mock_interview_summary,
)
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.reports.hr_report_pdf import generate_hr_pdf_report
from src.interviewsense.services.interview_history import save_completed_hr_interview
from src.interviewsense.utils.styling import scroll_to_top


_BRAND_LOGO_SVG = (
    '<svg width="26" height="26" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="15" cy="17" r="11" stroke="#f43f5e" stroke-width="2.6"/>'
    '<circle cx="15" cy="17" r="6.8" stroke="#f8fafc" stroke-width="2.2"/>'
    '<circle cx="15" cy="17" r="2.8" fill="#38bdf8"/>'
    '<path d="M16 16L26 6" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M22.5 5.5L26 6L26.5 9.5" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)

_MIC_SVG = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0"/><line x1="12" y1="17" x2="12" y2="21"/><line x1="8" y1="21" x2="16" y2="21"/>'
    "</svg>"
)
_CHAT_SVG = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'
    '<line x1="8" y1="9" x2="16" y2="9"/><line x1="8" y1="13" x2="13" y2="13"/>'
    "</svg>"
)
_CAM_SVG = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="2" y="6" width="14" height="12" rx="2"/><polygon points="22 8 16 12 22 16 22 8"/>'
    "</svg>"
)
_TARGET_SVG = (
    '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="#38bdf8"/>'
    "</svg>"
)


def _strip_blank_lines(text: str) -> str:
    """Removes blank lines so Streamlit 1.60 CommonMark never breaks HTML/style blocks."""
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def _safe_pct(val: Any) -> str:
    if val is None:
        return "N/A"
    try:
        return f"{int(round(float(val)))}%"
    except (TypeError, ValueError):
        return "N/A"


def _bar_row_html(label: str, pct_val: float | None, value_text: str, accent: str = "#22d3ee") -> str:
    """Compact metric row with a sleek dark horizontal progress bar."""
    if pct_val is None:
        width = 0
        bar_bg = "rgba(148,163,184,0.22)"
    else:
        width = max(0, min(100, int(round(pct_val))))
        bar_bg = accent
    return (
        f'<div class="hrr-bar-row">'
        f'<div class="hrr-bar-top"><span class="hrr-bar-lbl">{html.escape(label)}</span>'
        f'<span class="hrr-bar-val">{html.escape(value_text)}</span></div>'
        f'<div class="hrr-bar-track"><div class="hrr-bar-fill" style="width:{width}%;background:{bar_bg};"></div></div>'
        f"</div>"
    )


def _format_fillers_text(count: int, details: Dict[str, int] | None) -> str:
    if count <= 0:
        return "0 (None)"
    level = "Low" if count <= 2 else ("Moderate" if count <= 5 else "High")
    if details:
        top = sorted(details.items(), key=lambda kv: -kv[1])[:3]
        parts = ", ".join(f'"{k}" ({v})' for k, v in top)
        return f"{count} ({level}) — {parts}"
    return f"{count} ({level})"


def _format_repetitions_summary(reps: Dict[str, Any] | None) -> tuple[str, str]:
    """Returns (badge_text, detail_text) for detected repetitions."""
    if not isinstance(reps, dict):
        return "None detected", ""
    consec = reps.get("consecutive_repetitions") or []
    rep_words = reps.get("repeated_words") or {}
    rep_phrases = reps.get("repeated_phrases") or {}

    parts: List[str] = []
    if consec:
        samples = [
            f'"{item.get("token") or item.get("phrase", "")}" x{item.get("count", 2)}'
            for item in consec[:2]
            if item.get("token") or item.get("phrase")
        ]
        if samples:
            parts.append("Back-to-back: " + ", ".join(samples))
    if rep_phrases:
        top_p = sorted(rep_phrases.items(), key=lambda kv: -kv[1])[:2]
        parts.append("Phrases: " + ", ".join(f'"{p}" ({c}x)' for p, c in top_p))
    if rep_words:
        top_w = sorted(rep_words.items(), key=lambda kv: -kv[1])[:3]
        parts.append("Words: " + ", ".join(f'"{w}" ({c}x)' for w, c in top_w))

    if not parts:
        return "None detected", ""
    total = int(reps.get("total_repetitions", reps.get("total_repetition_events", 0)) or 0)
    badge = f"{total} detected" if total > 0 else "Observed"
    return badge, " · ".join(parts)


def _render_question_body(q_data: Dict[str, Any]) -> None:
    """Renders the dark-glass 3+2 analytics grid inside an expanded question accordion."""
    a_status = q_data.get("audio_status", "unavailable")
    v_status = q_data.get("video_status", "unavailable")
    transcript = str(q_data.get("transcript") or "")

    # 1. Transcript Card
    if a_status == "transcribed" and transcript.strip():
        transcript_html = f'<div class="hrr-transcript-text">{html.escape(transcript)}</div>'
    elif a_status == "silent":
        transcript_html = '<div class="hrr-empty-note">No speech was detected during this recording. Ensure your microphone is unmuted when speaking.</div>'
    else:
        transcript_html = '<div class="hrr-empty-note hrr-empty-warn">Audio capture or transcription was unavailable for this question (microphone or recognition issue).</div>'

    # 2. Audio Analysis Card
    if a_status == "transcribed":
        wpm = q_data.get("words_per_minute", 0.0)
        rate = str(q_data.get("speech_rate") or "—")
        words = int(q_data.get("word_count", 0) or 0)
        duration_s = float(q_data.get("duration_seconds", 0.0) or 0.0)
        length_status = str(q_data.get("answer_length_status") or "").replace("_", " ").capitalize()
        fillers = int(q_data.get("filler_words", 0) or 0)
        filler_text = _format_fillers_text(fillers, q_data.get("filler_details"))
        pauses = int(q_data.get("pauses", 0) or 0)
        fluency = int(round(float(q_data.get("fluency_score", 0) or 0)))
        rep_badge, rep_detail = _format_repetitions_summary(q_data.get("repetitions"))
        rep_color = "#fbbf24" if rep_detail else "#4ade80"
        rep_detail_html = (
            f'<div class="hrr-rep-detail">{html.escape(rep_detail)}</div>'
            if rep_detail
            else ""
        )
        dur_text = f"{int(round(duration_s))}s" + (f" ({length_status})" if length_status else "")
        filler_pct = max(0, min(100, fillers * 18))
        pause_pct = max(0, min(100, pauses * 22))
        fluency_accent = "#22c55e" if fluency >= 75 else ("#fbbf24" if fluency >= 50 else "#fb7185")
        audio_inner = (
            f'<div class="hrr-kv-row"><span>Speaking Rate</span><strong>{html.escape(str(wpm))} WPM ({html.escape(rate)})</strong></div>'
            f'<div class="hrr-kv-row"><span>Word Count</span><strong>{words} words</strong></div>'
            f'<div class="hrr-kv-row"><span>Duration</span><strong>{html.escape(dur_text)}</strong></div>'
            + _bar_row_html("Filler Words", filler_pct if fillers else 0, filler_text, "#f59e0b" if fillers > 2 else "#38bdf8")
            + _bar_row_html("Estimated Pauses", pause_pct if pauses else 0, f"{pauses}", "#38bdf8")
            + _bar_row_html("Fluency Indicator", fluency, f"{fluency}%", fluency_accent)
            + f'<div class="hrr-kv-row hrr-rep-row"><span>Repeated Words</span><strong style="color:{rep_color};">{html.escape(rep_badge)}</strong></div>'
            + rep_detail_html
        )
    elif a_status == "silent":
        audio_inner = '<div class="hrr-empty-note">0 words spoken. Silence recorded for this question window.</div>'
    else:
        audio_inner = '<div class="hrr-empty-note hrr-empty-warn">Speech metrics unavailable because audio could not be transcribed.</div>'

    # 3. Visual Analysis Card (strictly real multi-frame landmark telemetry)
    total_frames = int(q_data.get("total_frames", 0) or 0)
    face_frames = int(q_data.get("face_frames", 0) or 0)
    if v_status in ("detected", "intermittent"):
        face_vis = q_data.get("face_presence_pct")
        cam_facing = q_data.get("approx_camera_facing_pct")
        mov_level = str(q_data.get("movement_level") or q_data.get("movement") or "Unavailable")
        mov_pct_map = {
            "Low / Stable": 90,
            "low": 90,
            "Moderate / Natural": 70,
            "moderate": 70,
            "High / Active": 38,
            "high": 38,
        }
        mov_bar = mov_pct_map.get(mov_level, None)
        posture_str = str(q_data.get("posture") or "Unavailable")
        tilt_deg = q_data.get("shoulder_tilt_deg")
        upper_vis = bool(q_data.get("upper_body_visible", False))
        if upper_vis and tilt_deg is not None:
            posture_display = f"{posture_str} ({tilt_deg:.1f}° tilt)"
            posture_bar = 85 if abs(float(tilt_deg)) <= 5.0 else (65 if abs(float(tilt_deg)) <= 10.0 else 42)
        elif upper_vis:
            posture_display = posture_str
            posture_bar = 78
        elif posture_str.lower() not in ("unavailable", "none", ""):
            posture_display = posture_str
            posture_bar = None
        else:
            posture_display = "Unavailable"
            posture_bar = None

        gaze_val_text = f"{int(round(float(cam_facing)))}%" if cam_facing is not None else "N/A"
        vis_val_text = f"{int(round(float(face_vis)))}%" if face_vis is not None else "N/A"
        sample_note = (
            f"Sampled {face_frames}/{total_frames} frames (landmark estimates)"
            if total_frames > 0
            else "Single/summary frame telemetry (landmark estimates)"
        )
        visual_inner = (
            _bar_row_html("Face Visibility", face_vis, vis_val_text, "#22c55e" if (face_vis or 0) >= 80 else "#f59e0b")
            + _bar_row_html("Camera-Facing Gaze", cam_facing, gaze_val_text, "#22d3ee" if (cam_facing or 0) >= 65 else "#f59e0b")
            + _bar_row_html("Head Stability", mov_bar, mov_level, "#22c55e" if (mov_bar or 0) >= 70 else "#f59e0b")
            + _bar_row_html("Posture Alignment", posture_bar, posture_display, "#22c55e" if (posture_bar or 0) >= 70 else "#38bdf8")
            + f'<div class="hrr-sample-note">{html.escape(sample_note)}</div>'
        )
    else:
        visual_inner = '<div class="hrr-empty-note hrr-empty-warn">Face was not detected in captured frames for this question. Check lighting and camera framing.</div>'

    # 4 & 5. What Went Well / What to Improve
    well_items = q_data.get("what_went_well") or []
    imp_items = q_data.get("what_to_improve") or []
    well_li = "".join(f"<li>{html.escape(str(item))}</li>" for item in well_items) or "<li>No specific strengths recorded.</li>"
    imp_li = "".join(f"<li>{html.escape(str(item))}</li>" for item in imp_items) or "<li>Continue practising concise, structured responses.</li>"

    card_html = _strip_blank_lines(f"""
<div class="hrr-q-grid-top">
    <div class="hrr-subcard hrr-subcard-transcript">
        <div class="hrr-subcard-title"><span class="hrr-ic-cyan">▤</span> Your Response (Transcript)</div>
        {transcript_html}
    </div>
    <div class="hrr-subcard hrr-subcard-audio">
        <div class="hrr-subcard-title"><span class="hrr-ic-cyan">◉</span> Audio Analysis</div>
        {audio_inner}
    </div>
    <div class="hrr-subcard hrr-subcard-visual">
        <div class="hrr-subcard-title"><span class="hrr-ic-cyan">▣</span> Visual Analysis</div>
        {visual_inner}
    </div>
</div>
<div class="hrr-q-grid-bot">
    <div class="hrr-subcard hrr-subcard-well">
        <div class="hrr-subcard-title hrr-title-green">✓ What Went Well</div>
        <ul class="hrr-list">{well_li}</ul>
    </div>
    <div class="hrr-subcard hrr-subcard-improve">
        <div class="hrr-subcard-title hrr-title-amber">⚡ What to Improve</div>
        <ul class="hrr-list">{imp_li}</ul>
    </div>
</div>
""")
    st.markdown(card_html, unsafe_allow_html=True)


def _reset_hr_interview_state() -> None:
    """Clears all HR mock interview session state cleanly without touching auth or technical data."""
    st.session_state.current_page = "mode_selection"
    st.session_state.question_index = 0
    st.session_state.current_questions = []
    st.session_state.video_results = []
    st.session_state.audio_results = []
    st.session_state.frames = []
    st.session_state.is_recording = False
    st.session_state.analysis_done = False
    st.session_state.question_spoken = False
    st.session_state.hardware_verified = False
    st.session_state.last_audio_error = None
    st.session_state.hr_run_id = uuid.uuid4().hex
    st.session_state.hr_saved_session_id = None
    st.session_state.pop("evaluation_summary", None)
    st.session_state.pop("mock_interview_summary", None)


def _build_results_css() -> str:
    raw = """
div[data-testid="stElementContainer"]:has(#hr-results-style-marker),
div[data-testid="stElementContainer"]:has(#top-anchor),
div[data-testid="stElementContainer"]:has(iframe[title="streamlit.components.v1.html"]),
div[data-testid="stElementContainer"]:has(iframe[title="st.iframe"]),
div[data-testid="stElementContainer"]:has([data-testid="stCustomComponentV1"]) {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
[data-testid="stHeader"],
header[data-testid="stHeader"] {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    visibility: hidden !important;
}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: #030b1c !important;
}
#video-overlay {
    background: linear-gradient(180deg, rgba(2, 8, 24, 0.62) 0%, rgba(2, 8, 24, 0.72) 55%, rgba(2, 6, 20, 0.84) 100%) !important;
}
.main .block-container:has(#hr-results-style-marker),
.block-container:has(#hr-results-style-marker),
[data-testid="stMainBlockContainer"]:has(#hr-results-style-marker) {
    max-width: 1220px !important;
    width: 100% !important;
    padding: 4px clamp(1rem, 2.8vw, 2rem) 2rem clamp(1rem, 2.8vw, 2rem) !important;
    margin: 60px auto 0 auto !important;
    background: transparent !important;
    box-sizing: border-box !important;
}
.st-key-page_view_results,
.st-key-page_view_results > div[data-testid="stVerticalBlock"] {
    gap: 0.62rem !important;
    margin-top: 0 !important;
    padding-top: 0 !important;
}
.st-key-page_view_results div[data-testid="stVerticalBlock"] {
    gap: 0.58rem !important;
}
.hrr-hero {
    text-align: center;
    padding: 0.25rem 0 0.35rem 0;
}
.st-key-hr_results_header {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100vw !important;
    height: 60px !important;
    z-index: 1000000 !important;
    background: rgba(3, 10, 28, 0.88) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.24) !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.42) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 clamp(1rem, 3vw, 2.2rem) !important;
    margin: 0 !important;
    box-sizing: border-box !important;
}
.st-key-hr_results_header > div[data-testid="stVerticalBlock"],
.st-key-hr_results_header div[data-testid="stHorizontalBlock"],
.st-key-hr_results_header div[data-testid="stColumns"] {
    width: 100% !important;
    max-width: 1280px !important;
    height: 60px !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 auto !important;
}
.st-key-hr_results_header [data-testid="stColumn"],
.st-key-hr_results_header [data-testid="stElementContainer"],
.st-key-hr_results_header .stMarkdown,
.st-key-hr_results_header [data-testid="stMarkdownContainer"] {
    flex: 0 0 auto !important;
    display: flex !important;
    align-items: center !important;
    padding: 0 !important;
    margin: 0 !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
}
.hrr-brand {
    display: inline-flex;
    align-items: center;
    gap: 0.55rem;
    white-space: nowrap;
    font-size: 1.15rem;
    font-weight: 800;
    letter-spacing: -0.015em;
    color: #f8fafc;
    line-height: 1;
}
.hrr-brand-ai {
    color: #22d3ee;
    text-shadow: 0 0 14px rgba(34, 211, 238, 0.45);
}
.st-key-hr_results_header button {
    background: rgba(8, 22, 48, 0.78) !important;
    border: 1px solid rgba(56, 189, 248, 0.42) !important;
    color: #e0f2fe !important;
    border-radius: 999px !important;
    padding: 0.36rem 1.05rem !important;
    min-height: 36px !important;
    height: 36px !important;
    font-size: 0.86rem !important;
    font-weight: 700 !important;
    white-space: nowrap !important;
    box-shadow: 0 0 12px rgba(34, 211, 238, 0.14) !important;
    transition: all 0.2s ease !important;
}
.st-key-hr_results_header button:hover {
    background: rgba(14, 42, 82, 0.92) !important;
    border-color: #38bdf8 !important;
    color: #ffffff !important;
    box-shadow: 0 0 18px rgba(34, 211, 238, 0.35) !important;
}
.hrr-hero {
    text-align: center;
    padding: 0.35rem 0 0.55rem 0;
}
.hrr-complete-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.32rem 0.95rem;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 700;
    color: #4ade80;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(74, 222, 128, 0.42);
    box-shadow: 0 0 16px rgba(16, 185, 129, 0.18);
    margin-bottom: 0.42rem;
}
.hrr-hero-title {
    margin: 0;
    font-size: clamp(1.9rem, 3.3vw, 2.5rem);
    font-weight: 800;
    color: #f8fafc;
    letter-spacing: -0.02em;
    line-height: 1.15;
    text-shadow: 0 0 24px rgba(56, 189, 248, 0.25);
}
.hrr-hero-title span {
    color: #38bdf8;
}
.hrr-hero-sub {
    margin: 0.3rem 0 0 0;
    color: #94a3b8;
    font-size: 0.95rem;
}
.hrr-top-grid {
    display: grid;
    grid-template-columns: 1fr 2fr;
    gap: 0.95rem;
    margin-top: 0.25rem;
}
.hrr-glass {
    background: linear-gradient(155deg, rgba(8, 22, 48, 0.84) 0%, rgba(5, 14, 34, 0.90) 100%);
    border: 1px solid rgba(56, 189, 248, 0.32);
    border-radius: 16px;
    padding: 1.1rem 1.25rem;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(125, 211, 252, 0.14);
}
.hrr-verdict-card {
    text-align: center;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
}
.hrr-card-heading {
    color: #f1f5f9;
    font-size: 0.98rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.45rem;
}
.hrr-score-big {
    font-size: 2.9rem;
    font-weight: 800;
    line-height: 1.05;
    letter-spacing: -0.02em;
}
.hrr-score-big small {
    font-size: 1.5rem;
    color: #cbd5e1;
    font-weight: 700;
}
.hrr-verdict-pill {
    display: inline-block;
    margin-top: 0.5rem;
    padding: 0.26rem 1rem;
    border-radius: 999px;
    font-size: 0.88rem;
    font-weight: 700;
}
.hrr-verdict-note {
    margin-top: 0.52rem;
    font-size: 0.8rem;
    color: #cbd5e1;
    line-height: 1.4;
    max-width: 280px;
}
.hrr-overview-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.5rem;
    margin-top: 0.65rem;
    align-items: stretch;
}
.hrr-ov-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 0.45rem 0.35rem;
    border-right: 1px solid rgba(56, 189, 248, 0.16);
}
.hrr-ov-item:last-child {
    border-right: none;
}
.hrr-ov-ring {
    width: 52px;
    height: 52px;
    border-radius: 50%;
    border: 2px solid rgba(56, 189, 248, 0.65);
    background: rgba(14, 165, 233, 0.1);
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.22);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.48rem;
}
.hrr-ov-val {
    font-size: 1.45rem;
    font-weight: 800;
    color: #f8fafc;
    line-height: 1.1;
}
.hrr-ov-lbl {
    font-size: 0.78rem;
    color: #94a3b8;
    font-weight: 600;
    margin-top: 0.15rem;
    text-align: center;
}
.hrr-notice-bar {
    background: rgba(245, 158, 11, 0.12);
    border: 1px solid rgba(251, 191, 36, 0.42);
    border-radius: 12px;
    padding: 0.65rem 1rem;
    color: #fde68a;
    font-size: 0.85rem;
    line-height: 1.45;
}
.hrr-trio-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.9rem;
}
.hrr-trio-card {
    border-radius: 14px;
    padding: 0.95rem 1.05rem;
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
}
.hrr-card-green {
    background: linear-gradient(155deg, rgba(6, 44, 34, 0.72) 0%, rgba(5, 24, 24, 0.86) 100%);
    border: 1px solid rgba(74, 222, 128, 0.36);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.34);
}
.hrr-card-amber {
    background: linear-gradient(155deg, rgba(52, 36, 8, 0.70) 0%, rgba(28, 20, 8, 0.86) 100%);
    border: 1px solid rgba(251, 191, 36, 0.38);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.34);
}
.hrr-card-rose {
    background: linear-gradient(155deg, rgba(56, 16, 36, 0.70) 0%, rgba(30, 10, 22, 0.86) 100%);
    border: 1px solid rgba(251, 113, 133, 0.38);
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.34);
}
.hrr-trio-title {
    font-size: 0.95rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.42rem;
}
.hrr-title-green { color: #4ade80; }
.hrr-title-amber { color: #fbbf24; }
.hrr-title-rose { color: #fb7185; }
.hrr-list {
    margin: 0;
    padding-left: 1.05rem;
    color: #e2e8f0;
    font-size: 0.83rem;
    line-height: 1.5;
}
.hrr-list li {
    margin-bottom: 0.28rem;
}
.hrr-sec-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    margin: 0.4rem 0 0.15rem 0;
}
.hrr-sec-title {
    font-size: 1.08rem;
    font-weight: 800;
    color: #f8fafc;
    display: flex;
    align-items: center;
    gap: 0.45rem;
}
.hrr-count-pill {
    font-size: 0.78rem;
    font-weight: 700;
    color: #7dd3fc;
    background: rgba(8, 28, 58, 0.82);
    border: 1px solid rgba(56, 189, 248, 0.38);
    border-radius: 999px;
    padding: 0.22rem 0.78rem;
    white-space: nowrap;
}
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] details,
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"],
.st-key-hr_limits_expander [data-testid="stExpander"] details,
.st-key-hr_limits_expander details[data-testid="stExpander"] {
    background: rgba(7, 17, 36, 0.94) !important;
    background-color: #071124 !important;
    border: 1px solid rgba(56, 189, 248, 0.30) !important;
    border-radius: 12px !important;
    overflow: hidden !important;
    margin-bottom: 0.42rem !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.32) !important;
}
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary,
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"] > summary,
.st-key-hr_limits_expander [data-testid="stExpander"] summary,
.st-key-hr_limits_expander details[data-testid="stExpander"] > summary {
    background: linear-gradient(90deg, #0a1a38 0%, #071228 100%) !important;
    background-color: #0a1a38 !important;
    color: #f8fafc !important;
    padding: 0.72rem 1rem !important;
    border-radius: 11px !important;
    display: flex !important;
    align-items: center !important;
    gap: 0.65rem !important;
    cursor: pointer !important;
    transition: background 0.18s ease !important;
}
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary:hover,
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary:focus,
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary:focus-visible,
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary:active,
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"][open] > summary,
.st-key-hr_limits_expander [data-testid="stExpander"] summary:hover,
.st-key-hr_limits_expander [data-testid="stExpander"] summary:focus,
.st-key-hr_limits_expander [data-testid="stExpander"] summary:focus-visible,
.st-key-hr_limits_expander [data-testid="stExpander"] summary:active,
.st-key-hr_limits_expander details[data-testid="stExpander"][open] > summary {
    background: linear-gradient(90deg, #0e264c 0%, #0a1a38 100%) !important;
    background-color: #0e264c !important;
    color: #ffffff !important;
}
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"][open] > summary,
.st-key-hr_limits_expander details[data-testid="stExpander"][open] > summary {
    border-bottom: 1px solid rgba(56, 189, 248, 0.22) !important;
    border-bottom-left-radius: 0 !important;
    border-bottom-right-radius: 0 !important;
}
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"] > summary p,
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"] > summary span,
.st-key-hr_limits_expander details[data-testid="stExpander"] > summary p,
.st-key-hr_limits_expander details[data-testid="stExpander"] > summary span {
    color: #f8fafc !important;
    font-weight: 700 !important;
    font-size: 0.92rem !important;
}
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"] > summary [data-testid="stExpanderToggleIcon"],
.st-key-hr_limits_expander details[data-testid="stExpander"] > summary [data-testid="stExpanderToggleIcon"],
div[class*="st-key-hr_q_exp_"] details[data-testid="stExpander"] > summary svg,
.st-key-hr_limits_expander details[data-testid="stExpander"] > summary svg {
    color: #7dd3fc !important;
    fill: #7dd3fc !important;
}
div[class*="st-key-hr_q_exp_"] [data-testid="stExpander"] summary::after,
div[class*="st-key-hr_q_exp_"] details > summary::after {
    margin-left: auto;
    padding: 0.16rem 0.72rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 700;
    white-space: nowrap;
    flex-shrink: 0;
}
div[class*="st-key-hr_q_exp_"][class*="_answered"] [data-testid="stExpander"] summary::after,
div[class*="st-key-hr_q_exp_"][class*="_answered"] details > summary::after {
    content: "Answered";
    color: #4ade80;
    background: rgba(16, 185, 129, 0.16);
    border: 1px solid rgba(74, 222, 128, 0.44);
}
div[class*="st-key-hr_q_exp_"][class*="_unanswered"] [data-testid="stExpander"] summary::after,
div[class*="st-key-hr_q_exp_"][class*="_unanswered"] details > summary::after {
    content: "Unanswered";
    color: #fbbf24;
    background: rgba(245, 158, 11, 0.16);
    border: 1px solid rgba(251, 191, 36, 0.44);
}
div[class*="st-key-hr_q_exp_"][class*="_unavailable"] [data-testid="stExpander"] summary::after,
div[class*="st-key-hr_q_exp_"][class*="_unavailable"] details > summary::after {
    content: "Audio Unavailable";
    color: #fb7185;
    background: rgba(244, 63, 94, 0.16);
    border: 1px solid rgba(251, 113, 133, 0.44);
}
div[class*="st-key-hr_q_exp_"] div[data-testid="stExpanderDetails"],
div[class*="st-key-hr_q_exp_"] div[data-testid="stExpanderDetails"] > div,
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"],
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"] > div {
    background: rgba(5, 13, 30, 0.96) !important;
    color: #e2e8f0 !important;
}
div[class*="st-key-hr_q_exp_"] div[data-testid="stExpanderDetails"],
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"] {
    padding: 0.95rem 1.05rem !important;
    border: none !important;
}
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"] p,
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"] li,
.st-key-hr_limits_expander div[data-testid="stExpanderDetails"] strong {
    color: #cbd5e1 !important;
    font-size: 0.84rem !important;
}
.hrr-q-grid-top {
    display: grid;
    grid-template-columns: 1.35fr 1fr 1fr;
    gap: 0.78rem;
    margin-bottom: 0.75rem;
}
.hrr-q-grid-bot {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.78rem;
}
.hrr-subcard {
    background: rgba(10, 22, 46, 0.88);
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 12px;
    padding: 0.82rem 0.95rem;
}
.hrr-subcard-well {
    background: rgba(6, 40, 32, 0.56);
    border: 1px solid rgba(74, 222, 128, 0.34);
}
.hrr-subcard-improve {
    background: rgba(48, 34, 8, 0.54);
    border: 1px solid rgba(251, 191, 36, 0.34);
}
.hrr-subcard-title {
    color: #f1f5f9;
    font-size: 0.86rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.38rem;
}
.hrr-ic-cyan { color: #38bdf8; }
.hrr-transcript-text {
    color: #e2e8f0;
    font-size: 0.84rem;
    line-height: 1.56;
    white-space: pre-wrap;
    word-break: break-word;
}
.hrr-empty-note {
    color: #94a3b8;
    font-size: 0.83rem;
    font-style: italic;
    line-height: 1.5;
}
.hrr-empty-warn {
    color: #fda4af;
}
.hrr-kv-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.79rem;
    color: #94a3b8;
    padding: 0.16rem 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}
.hrr-kv-row strong {
    color: #f1f5f9;
    font-weight: 700;
    text-align: right;
}
.hrr-rep-row {
    margin-top: 0.28rem;
    border-bottom: none;
}
.hrr-rep-detail {
    color: #fde68a;
    font-size: 0.74rem;
    line-height: 1.38;
    margin-top: 0.18rem;
    background: rgba(245, 158, 11, 0.10);
    border: 1px solid rgba(251, 191, 36, 0.25);
    border-radius: 7px;
    padding: 0.28rem 0.48rem;
}
.hrr-bar-row {
    margin-top: 0.38rem;
}
.hrr-bar-top {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.4rem;
    font-size: 0.77rem;
    margin-bottom: 0.16rem;
}
.hrr-bar-lbl { color: #94a3b8; }
.hrr-bar-val { color: #f8fafc; font-weight: 700; text-align: right; }
.hrr-bar-track {
    width: 100%;
    height: 6px;
    background: rgba(148, 163, 184, 0.18);
    border-radius: 999px;
    overflow: hidden;
}
.hrr-bar-fill {
    height: 100%;
    border-radius: 999px;
}
.hrr-sample-note {
    margin-top: 0.45rem;
    font-size: 0.71rem;
    color: #64748b;
    line-height: 1.3;
}
.hrr-limits-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.55rem;
    margin-bottom: 0.7rem;
}
.hrr-limit-stat {
    background: rgba(10, 24, 52, 0.85);
    border: 1px solid rgba(56, 189, 248, 0.22);
    border-radius: 9px;
    padding: 0.45rem 0.65rem;
    text-align: center;
}
.hrr-limit-stat b { color: #38bdf8; font-size: 0.96rem; display: block; }
.hrr-limit-stat span { color: #94a3b8; font-size: 0.72rem; }
.st-key-hr_results_actions .stDownloadButton > button {
    width: 100% !important;
    max-width: none !important;
    background: linear-gradient(110deg, #0284c7, #06b6d4) !important;
    color: #ffffff !important;
    border: 1px solid rgba(125, 211, 252, 0.45) !important;
    border-radius: 12px !important;
    padding: 0.68rem 1.2rem !important;
    font-size: 0.92rem !important;
    font-weight: 700 !important;
    text-transform: none !important;
    letter-spacing: 0.01em !important;
    box-shadow: 0 6px 20px rgba(6, 182, 212, 0.35) !important;
    margin: 0 !important;
}
.st-key-hr_results_actions .stDownloadButton > button:hover {
    filter: brightness(1.12) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 10px 26px rgba(6, 182, 212, 0.5) !important;
}
.st-key-hr_results_actions .stButton > button {
    width: 100% !important;
    background: rgba(8, 22, 48, 0.84) !important;
    color: #e0f2fe !important;
    border: 1px solid rgba(56, 189, 248, 0.45) !important;
    border-radius: 12px !important;
    padding: 0.68rem 1.2rem !important;
    font-size: 0.92rem !important;
    font-weight: 700 !important;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.32) !important;
    margin: 0 !important;
}
.st-key-hr_results_actions .stButton > button:hover {
    background: rgba(14, 42, 82, 0.94) !important;
    border-color: #38bdf8 !important;
    color: #ffffff !important;
    transform: translateY(-1px) !important;
}
@media (max-width: 980px) {
    .hrr-top-grid, .hrr-trio-grid, .hrr-q-grid-top, .hrr-q-grid-bot {
        grid-template-columns: 1fr;
    }
    .hrr-overview-grid, .hrr-limits-grid {
        grid-template-columns: repeat(2, 1fr);
    }
    .hrr-ov-item { border-right: none; }
}
"""
    return f"<style>{_strip_blank_lines(raw)}</style>"


def render_results_page():
    """Renders the Mock HR Interview Results Dashboard with real analytics and PDF export."""
    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)
    st.markdown('<div id="hr-results-style-marker"></div>', unsafe_allow_html=True)
    st.markdown(_build_results_css(), unsafe_allow_html=True)
    scroll_to_top()

    # 1. Fixed Minimal Header (InterviewSense AI left + Back to Dashboard right)
    with st.container(key="hr_results_header"):
        h_left, h_right = st.columns([3, 1], vertical_alignment="center")
        with h_left:
            st.markdown(
                f'<div class="hrr-brand">{_BRAND_LOGO_SVG}<span>InterviewSense <span class="hrr-brand-ai">AI</span></span></div>',
                unsafe_allow_html=True,
            )
        with h_right:
            if st.button("Back to Dashboard", key="btn_hrr_back_dashboard", use_container_width=False):
                st.session_state.current_page = "progress_dashboard"
                scroll_to_top()
                st.rerun()

    # 2. Retrieve actual session data & run existing core pipeline
    questions = st.session_state.get("current_questions", [])
    v_results = st.session_state.get("video_results", [])
    a_results = st.session_state.get("audio_results", [])
    cand_name = st.session_state.get("candidate_name", "Candidate")

    scores = calculate_scores(v_results, a_results)
    feedback = generate_feedback(scores)
    summary = generate_mock_interview_summary(
        questions=questions,
        video_results=v_results,
        audio_results=a_results,
        scores=scores,
        feedback=feedback,
        candidate_name=cand_name,
    )

    total_q = int(summary.get("total_questions", 0) or 0)
    audio_q = int(summary.get("audio_questions_evaluated", 0) or 0)
    video_q = int(summary.get("video_questions_evaluated", 0) or 0)
    answered_count = int(summary.get("answered_count", audio_q) or 0)
    unanswered_count = int(summary.get("unanswered_count", 0) or 0)
    audio_unavail_count = int(summary.get("audio_unavailable_count", 0) or 0)
    overall_score = summary.get("overall_score", 0)
    verdict = str(summary.get("verdict") or "Needs Improvement")
    score_note = str(summary.get("score_note") or "")
    coverage_status = str(summary.get("coverage_status") or "Evaluation Complete")

    # Automatic atomic idempotent saving for completed HR interviews
    hr_is_complete = (
        total_q > 0
        and st.session_state.get("question_index", 0) >= total_q
        and len(v_results) >= total_q
        and len(a_results) >= total_q
    )
    if hr_is_complete:
        if not st.session_state.get("hr_run_id"):
            st.session_state.hr_run_id = uuid.uuid4().hex
        saved_hr = save_completed_hr_interview(
            summary,
            run_id=st.session_state.hr_run_id,
            is_complete=True,
        )
        if saved_hr is not None:
            st.session_state.hr_saved_session_id = saved_hr["session_id"]

    # Verdict palette strictly tied to existing generate_feedback() verdict
    if "Ready" in verdict and "Not" not in verdict:
        v_color, v_bg, v_border = "#4ade80", "rgba(16,185,129,0.16)", "rgba(74,222,128,0.48)"
    elif "Improvement" in verdict:
        v_color, v_bg, v_border = "#fbbf24", "rgba(245,158,11,0.16)", "rgba(251,191,36,0.48)"
    else:
        v_color, v_bg, v_border = "#fb7185", "rgba(244,63,94,0.16)", "rgba(251,113,133,0.48)"

    # 3. Hero Header
    st.markdown(
        _strip_blank_lines("""
<div class="hrr-hero">
    <div class="hrr-complete-pill">✓ HR Mock Interview Completed</div>
    <h1 class="hrr-hero-title">Your Interview <span>Results</span></h1>
    <p class="hrr-hero-sub">Detailed performance analysis and personalized feedback based on your recorded session.</p>
</div>
"""),
        unsafe_allow_html=True,
    )

    # 4. Top Row: Final Interview Verdict + Performance Overview
    comm_val = _safe_pct(summary.get("communication_score"))
    aq_val = _safe_pct(summary.get("answer_quality_score"))
    vis_val = _safe_pct(summary.get("visual_indicator_score"))
    ov_val = _safe_pct(overall_score)
    note_display = score_note if score_note else f"Session Coverage: {coverage_status}"

    st.markdown(
        _strip_blank_lines(f"""
<div class="hrr-top-grid">
    <div class="hrr-glass hrr-verdict-card">
        <div class="hrr-card-heading">Final Interview Verdict</div>
        <div class="hrr-score-big" style="color:{v_color};">{html.escape(str(overall_score))} <small>/ 100</small></div>
        <div class="hrr-verdict-pill" style="color:{v_color};background:{v_bg};border:1px solid {v_border};">{html.escape(verdict)}</div>
        <div class="hrr-verdict-note">{html.escape(note_display)}</div>
    </div>
    <div class="hrr-glass">
        <div class="hrr-card-heading"><span class="hrr-ic-cyan">📊</span> Performance Overview</div>
        <div class="hrr-overview-grid">
            <div class="hrr-ov-item">
                <div class="hrr-ov-ring">{_MIC_SVG}</div>
                <div class="hrr-ov-val">{html.escape(comm_val)}</div>
                <div class="hrr-ov-lbl">Communication</div>
            </div>
            <div class="hrr-ov-item">
                <div class="hrr-ov-ring">{_CHAT_SVG}</div>
                <div class="hrr-ov-val">{html.escape(aq_val)}</div>
                <div class="hrr-ov-lbl">Answer Quality</div>
            </div>
            <div class="hrr-ov-item">
                <div class="hrr-ov-ring">{_CAM_SVG}</div>
                <div class="hrr-ov-val">{html.escape(vis_val)}</div>
                <div class="hrr-ov-lbl">Visual Indicators</div>
            </div>
            <div class="hrr-ov-item">
                <div class="hrr-ov-ring">{_TARGET_SVG}</div>
                <div class="hrr-ov-val">{html.escape(ov_val)}</div>
                <div class="hrr-ov-lbl">Overall Score</div>
            </div>
        </div>
    </div>
</div>
"""),
        unsafe_allow_html=True,
    )

    # Real Audio/Video Partial Coverage Notice (only when genuinely incomplete)
    if total_q > 0 and audio_q < total_q:
        unavail = total_q - audio_q
        st.markdown(
            f'<div class="hrr-notice-bar">⚠️ <strong>Audio Notice:</strong> {unavail} of {total_q} question(s) could not be transcribed (microphone, silence, or recognition issue). Communication was evaluated from {audio_q} available response(s).</div>',
            unsafe_allow_html=True,
        )

    # 5. Three Distinct Feedback Cards (Key Strengths | Areas to Improve | Observations)
    strengths_items = summary.get("strengths") or ["Session completed with available sensor data."]
    improve_items = summary.get("improvements") or ["Continue practising structured, concise responses."]
    obs_items = list(summary.get("observations") or [])
    for crit in summary.get("critical_issues") or []:
        if crit not in obs_items:
            obs_items.append(crit)
    if not obs_items:
        obs_items = ["No additional delivery observations were recorded for this session."]

    s_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in strengths_items)
    i_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in improve_items)
    o_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in obs_items)

    st.markdown(
        _strip_blank_lines(f"""
<div class="hrr-trio-grid">
    <div class="hrr-trio-card hrr-card-green">
        <div class="hrr-trio-title hrr-title-green">✓ Key Strengths</div>
        <ul class="hrr-list">{s_li}</ul>
    </div>
    <div class="hrr-trio-card hrr-card-amber">
        <div class="hrr-trio-title hrr-title-amber">◎ Areas to Improve</div>
        <ul class="hrr-list">{i_li}</ul>
    </div>
    <div class="hrr-trio-card hrr-card-rose">
        <div class="hrr-trio-title hrr-title-rose">▲ Observations</div>
        <ul class="hrr-list">{o_li}</ul>
    </div>
</div>
"""),
        unsafe_allow_html=True,
    )

    # 6. Question-by-Question Evaluation (ALL initially collapsed, dark theme throughout)
    q_evals = summary.get("question_evaluations") or []
    st.markdown(
        _strip_blank_lines(f"""
<div class="hrr-sec-head">
    <div class="hrr-sec-title"><span class="hrr-ic-cyan">📚</span> Question-by-Question Evaluation</div>
    <div class="hrr-count-pill">{total_q} Questions · {answered_count} Answered</div>
</div>
"""),
        unsafe_allow_html=True,
    )

    if q_evals:
        for idx, q_data in enumerate(q_evals):
            q_num = idx + 1
            q_title = str(q_data.get("question") or f"Question {q_num}")
            a_status = str(q_data.get("audio_status") or "unavailable")
            badge_slug = (
                "answered"
                if a_status == "transcribed"
                else ("unanswered" if a_status == "silent" else "unavailable")
            )
            with st.container(key=f"hr_q_exp_{idx}_{badge_slug}"):
                with st.expander(f"Q{q_num}. {q_title}", expanded=False):
                    _render_question_body(q_data)
    else:
        st.info("No question responses were recorded during this session.")

    # 7. Evaluation Limitations & Methodology (dark navy header + dark expanded body)
    total_frames_all = sum(int(q.get("total_frames", 0) or 0) for q in q_evals)
    lim_items = summary.get("limitations") or []
    lim_li = "".join(f"<li>{html.escape(str(item))}</li>" for item in lim_items)

    with st.container(key="hr_limits_expander"):
        with st.expander("ⓘ  Evaluation Limitations & Methodology", expanded=False):
            st.markdown(
                _strip_blank_lines(f"""
<div class="hrr-limits-grid">
    <div class="hrr-limit-stat"><b>{total_q}</b><span>Questions Recorded</span></div>
    <div class="hrr-limit-stat"><b>{answered_count}/{total_q}</b><span>Answered (Speech)</span></div>
    <div class="hrr-limit-stat"><b>{video_q}/{total_q}</b><span>Face Verified</span></div>
    <div class="hrr-limit-stat"><b>{total_frames_all}</b><span>Frames Sampled</span></div>
</div>
<ul class="hrr-list">{lim_li}</ul>
"""),
                unsafe_allow_html=True,
            )

    # 8. Bottom Action Row (Download PDF Report | View Progress Dashboard | Restart Interview)
    pdf_bytes = generate_hr_pdf_report(summary)
    clean_date = datetime.now().strftime("%Y%m%d_%H%M")
    pdf_filename = f"InterviewSense_Mock_Report_{clean_date}.pdf"

    with st.container(key="hr_results_actions"):
        col_pdf, col_dash, col_restart = st.columns([1, 1, 1], gap="medium")
        with col_pdf:
            st.download_button(
                label="⬇  Download PDF Report",
                data=pdf_bytes,
                file_name=pdf_filename,
                mime="application/pdf",
                key="btn_hrr_download_pdf",
                use_container_width=True,
            )
        with col_dash:
            if st.button("View Progress Dashboard", key="btn_hrr_view_dashboard", use_container_width=True):
                st.session_state.current_page = "progress_dashboard"
                scroll_to_top()
                st.rerun()
        with col_restart:
            if st.button("Restart Interview", key="btn_hrr_restart", use_container_width=True):
                _reset_hr_interview_state()
                scroll_to_top()
                st.rerun()
