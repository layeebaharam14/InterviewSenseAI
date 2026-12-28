import streamlit as st
import random
import streamlit.components.v1 as components
import cv2
import time
import threading
import speech_recognition as sr
import re
import uuid
from datetime import datetime

from src.interviewsense.utils.styling import scroll_to_top, apply_css, render_html, speak_question
from src.interviewsense.analysis.video_analysis import (
    aggregate_video_analysis,
    analyze_technical_question_frames,
    calculate_overall_visual_analysis,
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
    normalize_technical_terms,
    record_and_transcribe_audio,
    transcribe_audio_file,
    get_temp_audio_path,
    cleanup_temp_audio,
)
import pandas as pd

# Local helpers (shared across UI modules via app_helpers)
from src.interviewsense.ui.media_permissions import reset_permission_state
from src.interviewsense.core.app_helpers import (
    TECHNICAL_DOMAIN_SKILLS,
    QUESTION_POOL,
    get_question_duration,
    get_technical_question_duration,
    get_camera,
    record_and_transcribe,
    record_technical_voice_answer,
    save_current_technical_answer,
)


def start_mock_interview():
    """Initializes and starts the original HR/Behavioural mock interview."""
    st.session_state.current_page = 'interview'
    
    # Select 5 questions
    selected_pool = random.sample(QUESTION_POOL, 4)
    st.session_state.current_questions = ["Tell me about yourself"] + selected_pool
    
    st.session_state.question_index = 0
    st.session_state.video_results = []
    st.session_state.audio_results = []
    st.session_state.question_spoken = False
    st.session_state.is_recording = False
    st.session_state.analysis_done = False
    st.session_state.hardware_verified = False
    reset_permission_state("hr")
    st.session_state.frames = []
    st.session_state.last_audio_error = None
    st.session_state.hr_run_id = uuid.uuid4().hex
    st.session_state.hr_saved_session_id = None
    scroll_to_top()
    st.rerun()



def render_mode_selection_page():
    """Renders the Interview Mode Selection page with Mock and Technical interview options."""
    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)
    scroll_to_top()

    # Scoped styling for mode selection spacing, Back to Home, and Progress Dashboard buttons
    raw_mode_css = """
div[data-testid="stElementContainer"]:has(#mode-selection-style-marker),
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
.block-container:has(#mode-selection-style-marker),
[data-testid="stMainBlockContainer"]:has(#mode-selection-style-marker) {
    max-width: 1120px !important;
    padding-top: 4px !important;
    padding-bottom: 1.2rem !important;
}
.st-key-page_view_mode_selection > div[data-testid="stVerticalBlock"] {
    gap: 0.4rem !important;
    margin-top: 0 !important;
    padding-top: 0 !important;
}
.st-key-mode_header_row {
    margin-top: -28px !important;
    margin-bottom: 0.1rem !important;
}
.st-key-mode_header_row div[data-testid="stHorizontalBlock"] {
    align-items: center !important;
}
.st-key-back_to_home_mode {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-back_to_home_mode button {
    background: rgba(8, 22, 54, 0.72) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border: 1.5px solid rgba(34, 211, 238, 0.55) !important;
    border-radius: 999px !important;
    color: #f8fafc !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    text-transform: none !important;
    height: 38px !important;
    min-height: 38px !important;
    width: auto !important;
    padding: 0 1.15rem 0 0.95rem !important;
    white-space: nowrap !important;
    box-shadow: 0 0 14px rgba(34, 211, 238, 0.14), inset 0 1px 0 rgba(186, 230, 253, 0.14) !important;
    transition: border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease !important;
}
.st-key-back_to_home_mode button p {
    color: #f8fafc !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
    margin: 0 !important;
}
.st-key-back_to_home_mode button [data-testid="stIconMaterial"] {
    color: #22d3ee !important;
    font-size: 1.08rem !important;
}
.st-key-back_to_home_mode button:hover {
    background: rgba(14, 116, 144, 0.28) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    box-shadow: 0 0 20px rgba(34, 211, 238, 0.32), inset 0 1px 0 rgba(186, 230, 253, 0.22) !important;
    transform: translateY(-1px) !important;
}
.st-key-mode_dash_row {
    margin-top: 0.95rem !important;
    margin-bottom: 0.25rem !important;
}
.st-key-btn_mode_progress_dashboard {
    display: flex !important;
    justify-content: center !important;
    width: 100% !important;
}
.st-key-btn_mode_progress_dashboard button {
    background: linear-gradient(145deg, rgba(10, 32, 72, 0.78) 0%, rgba(5, 18, 44, 0.86) 100%) !important;
    backdrop-filter: blur(16px) !important;
    -webkit-backdrop-filter: blur(16px) !important;
    border: 1.5px solid rgba(34, 211, 238, 0.58) !important;
    border-radius: 16px !important;
    color: #f8fafc !important;
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.015em !important;
    text-transform: none !important;
    height: 54px !important;
    min-height: 54px !important;
    padding: 0 2rem !important;
    width: 100% !important;
    max-width: 440px !important;
    margin: 0 auto !important;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38), 0 0 20px rgba(34, 211, 238, 0.16), inset 0 1px 0 rgba(186, 230, 253, 0.18) !important;
    transition: border-color 0.22s ease, background 0.22s ease, box-shadow 0.22s ease, transform 0.22s ease !important;
}
.st-key-btn_mode_progress_dashboard button p {
    color: #f8fafc !important;
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    margin: 0 !important;
}
.st-key-btn_mode_progress_dashboard button [data-testid="stIconMaterial"] {
    color: #22d3ee !important;
    font-size: 1.24rem !important;
    filter: drop-shadow(0 0 8px rgba(34, 211, 238, 0.45));
}
.st-key-btn_mode_progress_dashboard button:hover {
    background: linear-gradient(145deg, rgba(14, 48, 98, 0.86) 0%, rgba(8, 28, 62, 0.92) 100%) !important;
    border-color: #67e8f9 !important;
    color: #ffffff !important;
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.44), 0 0 28px rgba(34, 211, 238, 0.32), inset 0 1px 0 rgba(186, 230, 253, 0.28) !important;
    transform: translateY(-2px) !important;
}
.mode-card-container {
    background: linear-gradient(145deg, #0b1120, #0f172a);
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 16px;
    padding: 28px 24px 20px 24px;
    min-height: 380px;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    box-shadow: 0 4px 15px rgba(0, 0, 0, 0.4);
    transition: all 0.3s ease;
    margin-bottom: 12px;
}
.mode-card-container:hover {
    border-color: #38bdf8;
    transform: translateY(-4px);
    box-shadow: 0 10px 25px rgba(56, 189, 248, 0.2);
}
.mode-pill {
    display: inline-block;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    padding: 4px 10px;
    border-radius: 20px;
    margin-bottom: 12px;
}
.mode-pill-blue {
    background: rgba(56, 189, 248, 0.12);
    color: #38bdf8;
    border: 1px solid rgba(56, 189, 248, 0.3);
}
.mode-pill-purple {
    background: rgba(168, 85, 247, 0.12);
    color: #c084fc;
    border: 1px solid rgba(168, 85, 247, 0.3);
}
.mode-card-title {
    color: #ffffff;
    font-size: 1.55rem;
    font-weight: 700;
    margin-bottom: 10px;
    text-align: left;
}
.mode-card-desc {
    color: #94a3b8;
    font-size: 0.95rem;
    line-height: 1.6;
    text-align: left;
    margin-bottom: 16px;
}
.mode-card-list {
    list-style: none;
    padding: 0;
    margin: 0;
    text-align: left;
}
.mode-card-list li {
    color: #cbd5e1;
    font-size: 0.92rem;
    padding: 5px 0;
    display: flex;
    align-items: center;
    gap: 8px;
}
.mode-card-list li::before {
    content: "✦";
    color: #38bdf8;
    font-weight: bold;
}
.mode-card-list.purple li::before {
    color: #c084fc;
}
@media (prefers-reduced-motion: reduce) {
    .st-key-back_to_home_mode button,
    .st-key-btn_mode_progress_dashboard button {
        transition: none !important;
        transform: none !important;
    }
}
"""
    compact_mode_css = "\n".join(line.strip() for line in raw_mode_css.splitlines() if line.strip())
    st.markdown(f'<style>\n{compact_mode_css}\n</style>\n<div id="mode-selection-style-marker"></div>', unsafe_allow_html=True)

    with st.container(key="mode_header_row"):
        col_back, col_title, _ = st.columns([1.7, 4.9, 1.7], vertical_alignment="center")
        with col_back:
            if st.button("Back to Home", key="back_to_home_mode", icon=":material/arrow_back:", type="secondary"):
                st.session_state.current_page = 'landing'
                st.session_state.current_tab = 'Home'
                scroll_to_top()
                st.rerun()
                return
        with col_title:
            st.title("🎯 Choose Your Interview Mode")
    st.subheader("Select the type of interview you want to practice and improve your skills.")
    st.write("---")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown("""
        <div class="mode-card-container">
            <span class="mode-pill mode-pill-blue">HR & Behavioural</span>
            <div class="mode-card-title">Mock Interview</div>
            <div class="mode-card-desc">
                Practice real-world HR and behavioural interview questions to improve your confidence, communication, and interview readiness.
            </div>
            <ul class="mode-card-list">
                <li>HR interview questions</li>
                <li>Behavioural questions</li>
                <li>General interview questions</li>
                <li>Confidence and communication practice</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Start Mock Interview", key="btn_start_mock", type="primary", use_container_width=True):
            start_mock_interview()

    with col2:
        st.markdown("""
        <div class="mode-card-container">
            <span class="mode-pill mode-pill-purple">Domain & Skills</span>
            <div class="mode-card-title">Technical Interview</div>
            <div class="mode-card-desc">
                Test your technical knowledge with questions based on your selected domain and skills.
            </div>
            <ul class="mode-card-list purple">
                <li>Domain-based questions</li>
                <li>Skill-based questions</li>
                <li>Technical interview practice</li>
                <li>Programming and computer science concepts</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Start Technical Interview", key="btn_start_tech", type="primary", use_container_width=True):
            st.session_state.current_page = 'technical_setup'
            scroll_to_top()
            st.rerun()

    with st.container(key="mode_dash_row"):
        c_pd_l, c_pd_c, c_pd_r = st.columns([1.2, 2.2, 1.2])
        with c_pd_c:
            if st.button("Personal Progress Dashboard →", key="btn_mode_progress_dashboard", icon=":material/bar_chart:", type="secondary", width="stretch"):
                st.session_state.current_page = 'progress_dashboard'
                st.session_state.current_tab = 'Home'
                scroll_to_top()
                st.rerun()
