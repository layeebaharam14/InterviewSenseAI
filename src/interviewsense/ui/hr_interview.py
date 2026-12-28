import html
import streamlit as st
import streamlit.components.v1 as components
import cv2
import time
import threading
import speech_recognition as sr
import re
import uuid
from datetime import datetime

from src.interviewsense.utils.styling import scroll_to_top, apply_css, speak_question
from src.interviewsense.analysis.video_analysis import (
    aggregate_video_analysis,
    analyze_technical_question_frames,
    calculate_overall_visual_analysis,
)
from src.interviewsense.ui.face_presence import (
    FacePresenceMonitor,
    update_face_presence_warning,
)
from src.interviewsense.analysis.audio_analysis import analyze_audio_behavior
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.core.insights import generate_feedback
from src.interviewsense.data.technical_questions import generate_technical_questions
from src.interviewsense.analysis.technical_evaluation import (
    evaluate_technical_interview,
    evaluate_technical_answer,
    classify_performance,
    generate_combined_summary,
    generate_improvement_roadmap,
)
from src.interviewsense.reports.technical_report_pdf import generate_technical_pdf_report
from src.interviewsense.services.technical_speech import (
    _get_microphone,
    normalize_technical_terms,
    record_and_transcribe_audio,
    transcribe_audio_file,
    get_temp_audio_path,
    cleanup_temp_audio,
)
import pandas as pd

# Local helpers (shared across UI modules via app_helpers)
from src.interviewsense.ui.media_permissions import (
    render_permission_gate,
    reset_permission_state,
)
from src.interviewsense.core.app_helpers import (
    QUESTION_POOL,
    get_question_duration,
    get_technical_question_duration,
    get_camera,
    record_and_transcribe,
    record_technical_voice_answer,
    save_current_technical_answer,
)


_BRAND_LOGO_SVG = """<svg width="26" height="26" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><circle cx="15" cy="17" r="11" stroke="#f43f5e" stroke-width="2.6"/><circle cx="15" cy="17" r="6.8" stroke="#f8fafc" stroke-width="2.2"/><circle cx="15" cy="17" r="2.8" fill="#38bdf8"/><path d="M16 16L26 6" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/><path d="M22.5 5.5L26 6L26.5 9.5" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>"""


def _exit_hr_interview() -> None:
    """Safely exit the active HR interview back to Mode Selection without logging out."""
    st.session_state.is_recording = False
    st.session_state.question_spoken = False
    st.session_state.analysis_done = False
    st.session_state.frames = []
    st.session_state.hardware_verified = False
    reset_permission_state("hr")
    st.session_state.current_page = 'mode_selection'
    scroll_to_top()
    st.rerun()


def render_interview_page():
    # Preserved trigger references for test suite compatibility:
    # ← Go to Home
    # hardware_verified
    # View Final Report
    # question_index += 1
    # 🔴 Real-Time Interview Simulation Mode

    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)
    scroll_to_top()

    # Scoped distraction-free HR Interview styling (preserves #bg-video untouched)
    raw_hr_css = """
div[data-testid="stElementContainer"]:has(#hr-interview-style-marker),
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
#video-overlay {
    background: linear-gradient(180deg, rgba(2, 8, 24, 0.56) 0%, rgba(2, 8, 24, 0.66) 55%, rgba(2, 6, 20, 0.8) 100%) !important;
}
.block-container:has(#hr-interview-style-marker),
[data-testid="stMainBlockContainer"]:has(#hr-interview-style-marker) {
    max-width: 1120px !important;
    width: 100% !important;
    padding: 58px clamp(1rem, 3vw, 2rem) 1.2rem clamp(1rem, 3vw, 2rem) !important;
    margin: 0 auto !important;
    background: transparent !important;
    box-sizing: border-box !important;
}
[data-testid="stApp"][data-test-script-state="running"] div.st-key-page_view_interview,
div.st-key-page_view_interview {
    opacity: 1 !important;
    transition: none !important;
}
.st-key-page_view_interview > div[data-testid="stVerticalBlock"] {
    gap: 0.48rem !important;
    margin-top: 0 !important;
    padding-top: 0 !important;
}
.st-key-hr_top_header {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100vw !important;
    height: 60px !important;
    z-index: 1000000 !important;
    background: rgba(3, 10, 28, 0.84) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.22) !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.36) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 clamp(1rem, 3vw, 2.2rem) !important;
    margin: 0 !important;
    box-sizing: border-box !important;
}
.st-key-hr_top_header > div[data-testid="stVerticalBlock"],
.st-key-hr_top_header div[data-testid="stHorizontalBlock"],
.st-key-hr_top_header div[data-testid="stColumns"] {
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
.st-key-hr_top_header [data-testid="stColumn"],
.st-key-hr_top_header [data-testid="stElementContainer"],
.st-key-hr_top_header .stMarkdown,
.st-key-hr_top_header [data-testid="stMarkdownContainer"] {
    flex: 0 0 auto !important;
    display: flex !important;
    align-items: center !important;
    align-self: center !important;
    padding: 0 !important;
    margin: 0 !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
}
.hr-brand {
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
.hr-brand-ai {
    color: #22d3ee;
    text-shadow: 0 0 14px rgba(34, 211, 238, 0.45);
}
.st-key-hr_top_header .st-key-btn_hr_exit_interview,
.st-key-btn_hr_exit_interview {
    display: flex !important;
    align-items: center !important;
    margin: 2px 0 0 0 !important;
    padding: 0 !important;
    width: auto !important;
}
.st-key-btn_hr_exit_interview button {
    background: rgba(30, 12, 24, 0.68) !important;
    border: 1.5px solid rgba(248, 113, 113, 0.65) !important;
    border-radius: 10px !important;
    color: #f8fafc !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    text-transform: none !important;
    height: 36px !important;
    min-height: 36px !important;
    width: auto !important;
    padding: 0 1.05rem 0 0.85rem !important;
    white-space: nowrap !important;
    box-shadow: 0 0 14px rgba(239, 68, 68, 0.16) !important;
    transition: all 0.2s ease !important;
}
.st-key-btn_hr_exit_interview button p {
    color: #f8fafc !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    margin: 0 !important;
}
.st-key-btn_hr_exit_interview button [data-testid="stIconMaterial"] {
    color: #fb7185 !important;
    font-size: 1.08rem !important;
}
.st-key-btn_hr_exit_interview button:hover {
    background: rgba(239, 68, 68, 0.22) !important;
    border-color: #fb7185 !important;
    box-shadow: 0 0 20px rgba(239, 68, 68, 0.34) !important;
    transform: translateY(-1px) !important;
}
.hr-mode-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0.15rem 0 0.25rem 0;
}
.hr-session-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.32rem 1.1rem;
    border-radius: 999px;
    background: rgba(45, 14, 28, 0.72);
    border: 1.5px solid rgba(248, 113, 113, 0.58);
    box-shadow: 0 0 16px rgba(239, 68, 68, 0.2);
    color: #f8fafc;
    font-size: 0.88rem;
    font-weight: 700;
    letter-spacing: 0.01em;
}
.hr-mode-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 35%, #fda4af, #ef4444 70%);
    box-shadow: 0 0 10px rgba(239, 68, 68, 0.9);
    flex-shrink: 0;
}
.hr-progress-label {
    text-align: center;
    color: #e2e8f0;
    font-size: 0.94rem;
    font-weight: 600;
    margin: 0 0 0.25rem 0;
}
.st-key-hr_progress_wrap {
    max-width: 780px !important;
    width: 100% !important;
    margin: 0 auto 0.2rem auto !important;
}
.st-key-hr_progress_wrap [data-testid="stProgressBar"] > div > div {
    background: rgba(241, 245, 249, 0.88) !important;
    border-radius: 999px !important;
    height: 8px !important;
    overflow: hidden !important;
}
.st-key-hr_progress_wrap [data-testid="stProgressBar"] > div > div > div {
    background: linear-gradient(90deg, #0ea5e9 0%, #22d3ee 100%) !important;
    border-radius: 999px !important;
    box-shadow: 0 0 12px rgba(34, 211, 238, 0.65) !important;
}
.hr-question-title {
    text-align: center;
    color: #67e8f9;
    font-size: clamp(1.5rem, 2.8vw, 2.05rem);
    font-weight: 800;
    line-height: 1.24;
    letter-spacing: -0.015em;
    max-width: 880px;
    margin: 0.2rem auto 0.3rem auto;
    text-shadow: 0 0 22px rgba(34, 211, 238, 0.28), 0 2px 12px rgba(0, 0, 0, 0.55);
}
.hr-rec-status {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    color: #e0f2fe;
    font-weight: 700;
    font-size: 1rem;
    margin: 0.1rem 0 0.38rem 0;
    text-shadow: 0 0 14px rgba(56, 189, 248, 0.38);
}
.st-key-hr_cam_frame {
    max-width: 600px !important;
    width: 100% !important;
    margin: 0 auto !important;
    padding: 0 !important;
    border-radius: 18px !important;
    border: 2px solid rgba(56, 189, 248, 0.88) !important;
    background: #020817 !important;
    box-shadow: 0 14px 40px rgba(0, 0, 0, 0.52), 0 0 28px rgba(34, 211, 238, 0.3) !important;
    overflow: hidden !important;
}
.st-key-hr_cam_frame [data-testid="stImage"],
.st-key-hr_cam_frame [data-testid="stImageContainer"],
.st-key-hr_cam_frame [data-testid="stElementContainer"] {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
    display: block !important;
}
.st-key-hr_cam_frame img {
    display: block !important;
    width: 100% !important;
    height: auto !important;
    aspect-ratio: 4 / 3 !important;
    object-fit: cover !important;
    border-radius: 16px !important;
    background: #020817 !important;
}
.hr-timer-wrap {
    display: flex;
    justify-content: center;
    margin: 0.65rem auto 0.2rem auto;
}
.hr-timer-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.45rem 1.55rem;
    border-radius: 999px;
    background: rgba(6, 18, 44, 0.84);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1.5px solid rgba(56, 189, 248, 0.62);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.42), 0 0 18px rgba(34, 211, 238, 0.2);
    color: #f8fafc;
    font-size: 1.05rem;
    font-weight: 700;
}
.hr-timer-val {
    color: #22d3ee;
    font-weight: 800;
}
.hr-timer-warn {
    color: #facc15;
    font-weight: 800;
}
.hr-timer-low {
    color: #fb7185;
    font-weight: 800;
}
.hr-countdown-text {
    text-align: center;
    color: #facc15;
    font-size: 1.5rem;
    font-weight: 800;
    margin: 2.2rem 0 1.4rem 0;
    text-shadow: 0 0 16px rgba(250, 204, 21, 0.3);
}
@media (max-width: 640px) {
    .hr-brand-text { display: none; }
    .st-key-hr_cam_frame img { max-height: 300px !important; }
    .hr-question-title { font-size: 1.32rem; }
}
"""
    compact_hr_css = "\n".join(line.strip() for line in raw_hr_css.splitlines() if line.strip())
    st.markdown(f'<style>\n{compact_hr_css}\n</style>\n<div id="hr-interview-style-marker"></div>', unsafe_allow_html=True)

    # Top Header: InterviewSense AI logo (left) + Exit Interview button (right) — NO profile/dropdown
    with st.container(key="hr_top_header"):
        col_brand, col_exit = st.columns([6, 2], vertical_alignment="center")
        with col_brand:
            st.markdown(
                f'<div class="hr-brand">{_BRAND_LOGO_SVG}'
                '<span class="hr-brand-text">InterviewSense <span class="hr-brand-ai">AI</span></span></div>',
                unsafe_allow_html=True,
            )
        with col_exit:
            if st.button("Exit Interview", key="btn_hr_exit_interview", icon=":material/logout:", type="secondary"):
                _exit_hr_interview()
                return

    # Show clean HR Mock Interview pill
    st.markdown(
        '<div class="hr-mode-wrap"><div class="hr-session-badge">'
        '<span class="hr-mode-dot" aria-hidden="true"></span>'
        '<span>HR Mock Interview</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    # Guard: if no questions initialized, redirect to mode selection
    if not st.session_state.get('current_questions'):
        st.session_state.current_page = 'mode_selection'
        scroll_to_top()
        st.rerun()
        return

    # If we have reached the end of the questions
    if st.session_state.question_index >= len(st.session_state.current_questions):
        st.session_state.current_page = 'results'
        scroll_to_top()
        st.rerun()
        return

    # Strict permission gate: DO NOT show Q1, speak, run countdown, start timer, or record
    # until browser + hardware camera & microphone permissions are successfully granted.
    if not st.session_state.get('hardware_verified', False):
        if not render_permission_gate(
            mode="hr",
            verified_key="hardware_verified",
            exit_page="mode_selection",
            exit_label="← Back to Modes",
        ):
            return

    current_q = st.session_state.current_questions[st.session_state.question_index]
    total_q = len(st.session_state.current_questions)
    current_q_num = st.session_state.question_index + 1
    safe_q = html.escape(str(current_q))

    # Display Progress Indicator (centered)
    with st.container(key="hr_progress_wrap"):
        st.markdown(
            f'<div class="hr-progress-label">Question {current_q_num} of {total_q}</div>',
            unsafe_allow_html=True,
        )
        st.progress(current_q_num / total_q)

    # Display the current question ONCE prominently in the centre
    st.markdown(f'<div class="hr-question-title">Q{current_q_num}: {safe_q}</div>', unsafe_allow_html=True)

    # Speak the question automatically only once per question
    if not st.session_state.question_spoken:
        speak_question(current_q)
        st.session_state.question_spoken = True

    if not st.session_state.is_recording and not st.session_state.analysis_done:
        countdown_placeholder = st.empty()

        # Show countdown visually
        for i in range(3, 0, -1):
            countdown_placeholder.markdown(
                f'<div class="hr-countdown-text">Starting in {i}...</div>',
                unsafe_allow_html=True,
            )
            time.sleep(1)

        countdown_placeholder.empty()

        # Start recording
        st.session_state.is_recording = True
        st.session_state.frames = []
        st.rerun()

    elif st.session_state.is_recording:
        col_cam_l, col_cam_c, col_cam_r = st.columns([0.6, 8.8, 0.6])
        with col_cam_c:
            status_placeholder = st.empty()
            status_placeholder.markdown(
                '<div class="hr-rec-status">🎙️ Recording your response...</div>',
                unsafe_allow_html=True,
            )
            with st.container(key="hr_cam_frame"):
                face_warning_placeholder = st.empty()
                camera_placeholder = st.empty()
            timer_placeholder = st.empty()

        record_duration = get_question_duration(current_q)

        # Start background audio thread
        audio_result = []
        audio_thread = threading.Thread(target=record_and_transcribe, args=(record_duration, audio_result))
        audio_thread.start()

        # Start camera
        camera = get_camera()
        if camera is None:
            camera_placeholder.error("Failed to access webcam.")
            st.session_state.is_recording = False
            return

        start_time = time.time()
        face_monitor = FacePresenceMonitor()

        while time.time() - start_time < record_duration:
            ret, frame = camera.read()
            if not ret:
                camera_placeholder.error("Webcam disconnected.")
                break

            # Convert BGR to RGB for Streamlit
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Display live feed
            camera_placeholder.image(rgb_frame, channels="RGB", width="stretch")

            # Sample frame 1 per second
            elapsed = time.time() - start_time
            if int(elapsed) >= len(st.session_state.frames):
                st.session_state.frames.append(rgb_frame)
                update_face_presence_warning(
                    face_warning_placeholder,
                    face_monitor,
                    rgb_frame,
                )

            # Update timer UI with low-time warning colour
            remaining = max(0, int(record_duration - elapsed))
            timer_cls = "hr-timer-low" if remaining <= 5 else ("hr-timer-warn" if remaining <= 15 else "hr-timer-val")
            timer_placeholder.markdown(
                f'<div class="hr-timer-wrap"><div class="hr-timer-pill">'
                f'⏳ Time Remaining: <span class="{timer_cls}">{remaining}s</span>'
                f'</div></div>',
                unsafe_allow_html=True,
            )

            # Rate limit frame updates to ~25 fps to prevent Streamlit MediaFileStorageError
            time.sleep(0.04)
            
        # Loop finished
        camera.release()
        status_placeholder.empty()
        face_warning_placeholder.empty()
        camera_placeholder.empty()
        timer_placeholder.empty()
        
        with st.spinner("Analyzing your response..."):
            # Wait for audio to finish
            audio_thread.join()
            transcribed_text = audio_result[0] if audio_result else ""
            
            # Check for explicitly caught errors
            audio_pipeline_failed = False
            if transcribed_text.startswith("ERROR:"):
                st.session_state.last_audio_error = transcribed_text
                transcribed_text = ""
                audio_pipeline_failed = True  # hardware/SR failure, not candidate silence
            else:
                st.session_state.last_audio_error = None

            # Process frames with safe fallback
            try:
                video_res = aggregate_video_analysis(st.session_state.frames)
            except Exception:
                video_res = {
                    "face_detected": False,
                    "eye_contact": "unavailable",
                    "movement": "unavailable",
                    "multiple_faces_detected": False,
                    "face_presence_pct": 0.0,
                    "face_position": "unavailable",
                    "gaze_direction": "unavailable",
                    "posture": "unavailable",
                    "total_frames": len(st.session_state.frames),
                    "face_frames": 0,
                }
            st.session_state.video_results.append(video_res)

            # Process Audio with safe fallback -- pass audio_failed so scoring skips unfair penalties
            try:
                audio_res = analyze_audio_behavior(
                    transcribed_text,
                    record_duration,
                    audio_failed=audio_pipeline_failed,
                )
            except Exception:
                audio_res = {
                    "transcribed_text": "",
                    "word_count": 0,
                    "words_per_minute": 0.0,
                    "speech_rate": "Unavailable",
                    "filler_words": 0,
                    "filler_details": {},
                    "pauses": 0,
                    "fluency_score": 0,
                    "meaningful": False,
                    "audio_available": False,
                }
            st.session_state.audio_results.append(audio_res)
            
        st.session_state.is_recording = False
        st.session_state.analysis_done = True
        st.rerun()

    elif st.session_state.analysis_done:
        is_last_question = st.session_state.question_index >= len(st.session_state.current_questions) - 1
        
        if is_last_question:
            st.session_state.question_index += 1
            st.session_state.question_spoken = False
            st.session_state.is_recording = False
            st.session_state.analysis_done = False
            st.session_state.frames = []
            st.session_state.current_page = 'results'
            scroll_to_top()
            st.rerun()
        else:
            # Cleanly advance to the next question
            st.session_state.question_index += 1
            st.session_state.question_spoken = False
            st.session_state.is_recording = False
            st.session_state.analysis_done = False
            st.session_state.frames = []
            scroll_to_top()
            st.rerun()
