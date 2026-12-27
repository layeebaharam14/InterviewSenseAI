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

from src.interviewsense.auth import get_current_user, logout_user_session
from src.interviewsense.services.progress_dashboard import (
    _format_display_date,
    calculate_overall_statistics,
    get_completed_user_sessions,
)
from src.interviewsense.utils.styling import scroll_to_top, apply_css, speak_question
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

_PH_START_ICON = """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.22)"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>"""
_PH_DASH_ICON = """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#818cf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#60a5fa"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#22d3ee"/></svg>"""
_PH_MOTIV_ICON = """<svg width="36" height="36" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="13" r="8" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><circle cx="11" cy="13" r="4.5" stroke="#7dd3fc" stroke-width="1.8"/><circle cx="11" cy="13" r="1.5" fill="#bae6fd"/><path d="M12 12l8-8M17 4h3v3" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
_PH_STAT_ICONS = (
    """<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9 11l3 3 7-7" stroke="#22d3ee" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/></svg>""",
    """<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.6 0-7 1.3-7 3.8V19h9v-2c0-1.1.4-2.1 1-2.9-.7-.1-1.9-.1-3-.1Zm8 0c-.3 0-.6 0-1 .1 1.1.8 1.9 1.9 1.9 3.3V19H23v-2.2c0-2.5-4.4-3.8-7-3.8Z" fill="#38bdf8"/></svg>""",
    """<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8.5 8L4 12l4.5 4M15.5 8L20 12l-4.5 4M13.5 5.5l-3 13" stroke="#a78bfa" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    """<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 16.9l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z" stroke="#22d3ee" stroke-width="2" stroke-linejoin="round" fill="rgba(34,211,238,0.18)"/></svg>""",
)


def _format_summary_snippet(summary: str | None, max_len: int = 115) -> str:
    """Extract a clean single-line preview from feedback_summary without mutating stored text."""
    if not summary:
        return "Completed interview saved to your history."
    compact = " ".join(str(summary).replace("|", " · ").split())
    if len(compact) > max_len:
        compact = compact[: max_len - 1].rstrip() + "…"
    return html.escape(compact)


def _render_unified_navbar() -> None:
    """Render a clean fixed private header with logo, profile name, and Logout."""
    user = get_current_user()
    display_name = (
        html.escape(str(user.get("name") or user.get("email") or "User"))
        if user is not None
        else None
    )

    raw_nav_css = """
div[data-testid="stElementContainer"]:has(#unified-navbar-css),
div[data-testid="stElementContainer"]:has(#top-anchor),
div[data-testid="stElementContainer"]:has(#landing-page-marker) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
[data-testid="stHeaderActionElements"] {
    display: none !important;
}
.st-key-top_header_bar {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100vw !important;
    height: 66px !important;
    z-index: 1000000 !important;
    background: rgba(3, 10, 28, 0.78) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.24) !important;
    box-shadow: 0 6px 26px rgba(0, 0, 0, 0.36) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 clamp(1rem, 3vw, 2.6rem) !important;
    box-sizing: border-box !important;
}
.st-key-top_header_bar > div[data-testid="stVerticalBlock"],
.st-key-top_header_bar div[data-testid="stHorizontalBlock"],
.st-key-top_header_bar div[data-testid="stColumns"] {
    width: 100% !important;
    max-width: 1280px !important;
    height: 66px !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 1rem !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 auto !important;
}
.st-key-top_header_bar [data-testid="stColumn"],
.st-key-top_header_bar div[data-testid="column"],
.st-key-top_header_bar [data-testid="stElementContainer"] {
    display: flex !important;
    align-items: center !important;
    padding: 0 !important;
    margin: 0 !important;
    min-width: 0 !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
}
.nav-brand {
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
.nav-brand-ai {
    color: #22d3ee;
    text-shadow: 0 0 14px rgba(34, 211, 238, 0.45);
}
.st-key-nav_user_group {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: flex-end !important;
    gap: 0.75rem !important;
    padding: 0 !important;
    margin: 0 0 0 auto !important;
    background: transparent !important;
    width: auto !important;
}
.st-key-nav_user_group > div[data-testid="stHorizontalBlock"],
.st-key-nav_user_group > div[data-testid="stVerticalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: flex-end !important;
    gap: 0.75rem !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}
.nav-user-profile {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    color: #e2e8f0;
    font-size: 0.88rem;
    font-weight: 600;
    white-space: nowrap;
    max-width: 210px;
    padding-right: 0.75rem;
    border-right: 1px solid rgba(56, 189, 248, 0.24);
    line-height: 1.2;
}
.nav-user-icon {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.42);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    color: #7dd3fc;
}
.nav-user-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 165px;
}
.st-key-auth_logout_button {
    display: flex !important;
    align-items: center !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-auth_logout_button .stButton,
.st-key-nav_user_group .stButton {
    display: flex !important;
    align-items: center !important;
    margin: 0 !important;
    padding: 0 !important;
    width: auto !important;
}
.st-key-auth_logout_button button {
    background: rgba(15, 23, 42, 0.68) !important;
    border: 1px solid rgba(56, 189, 248, 0.38) !important;
    border-radius: 999px !important;
    color: #e2e8f0 !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.015em !important;
    padding: 0 1rem !important;
    min-height: 34px !important;
    height: 34px !important;
    margin: 0 !important;
    width: auto !important;
    white-space: nowrap !important;
    box-shadow: none !important;
    transition: all 0.22s ease !important;
}
.st-key-auth_logout_button button:hover {
    background: rgba(14, 116, 144, 0.28) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    box-shadow: 0 0 16px rgba(34, 211, 238, 0.28) !important;
}
@media (max-width: 640px) {
    .nav-brand-text { display: none; }
    .nav-user-name { max-width: 96px; }
    .st-key-top_header_bar { height: 58px !important; padding: 0 0.8rem !important; }
    .st-key-top_header_bar > div[data-testid="stVerticalBlock"] { height: 58px !important; }
}
"""
    compact_nav_css = "\n".join(line.strip() for line in raw_nav_css.splitlines() if line.strip())
    st.markdown(f"<style>\n{compact_nav_css}\n</style>\n<div id=\"unified-navbar-css\"></div>", unsafe_allow_html=True)

    with st.container(key="top_header_bar"):
        col_brand, col_user = st.columns([5.5, 4.5], vertical_alignment="center")
        with col_brand:
            st.markdown(
                f'<div class="nav-brand">{_BRAND_LOGO_SVG}'
                '<span class="nav-brand-text">InterviewSense <span class="nav-brand-ai">AI</span></span></div>',
                unsafe_allow_html=True,
            )
        with col_user:
            if display_name is not None:
                with st.container(key="nav_user_group"):
                    st.markdown(
                        '<div class="nav-user-profile" title="' + display_name + '">'
                        '<span class="nav-user-icon">'
                        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
                        '<circle cx="12" cy="8" r="4"></circle>'
                        '<path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"></path></svg></span>'
                        f'<span class="nav-user-name">{display_name}</span></div>',
                        unsafe_allow_html=True,
                    )
                    if st.button("Logout", key="auth_logout_button", type="secondary"):
                        logout_user_session()
                        scroll_to_top()
                        st.rerun()


def render_landing_page():
    """Render the private authenticated InterviewSense AI application Home page."""
    st.markdown('<div id="top-anchor"></div><div id="landing-page-marker"></div>', unsafe_allow_html=True)
    scroll_to_top()
    st.session_state.current_tab = "Home"
    _render_unified_navbar()

    if st.session_state.current_tab == "Home":
        # Preserve the EXACT existing background video (#bg-video) behind all glassmorphism cards
        raw_home_css = """
div[data-testid="stElementContainer"]:has(#home-bg-injector) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
#video-overlay {
    background: linear-gradient(180deg, rgba(2, 8, 24, 0.56) 0%, rgba(2, 8, 24, 0.64) 55%, rgba(2, 6, 20, 0.78) 100%) !important;
}
.block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 1240px !important;
    width: 100% !important;
    padding: 86px clamp(1.1rem, 3vw, 2.2rem) 2.5rem clamp(1.1rem, 3vw, 2.2rem) !important;
    margin: 0 auto !important;
    background: transparent !important;
    animation: none !important;
    box-sizing: border-box !important;
}
.st-key-ph_actions_row div[data-testid="stHorizontalBlock"],
.st-key-ph_welcome_row div[data-testid="stHorizontalBlock"],
.st-key-ph_recent_head div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}
.st-key-ph_welcome_row {
    margin-bottom: 1.45rem !important;
}
.ph-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.34rem 0.92rem;
    border-radius: 999px;
    background: rgba(16, 26, 62, 0.72);
    border: 1px solid rgba(56, 189, 248, 0.42);
    box-shadow: 0 0 18px rgba(56, 189, 248, 0.14);
    color: #bae6fd;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    margin-bottom: 0.85rem;
}
.ph-welcome-title {
    font-size: clamp(2.15rem, 4.1vw, 3.2rem) !important;
    font-weight: 800 !important;
    line-height: 1.12 !important;
    letter-spacing: -0.025em !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.6rem 0 !important;
    text-shadow: 0 2px 18px rgba(0, 0, 0, 0.45) !important;
}
.ph-welcome-title > span[id] {
    color: #ffffff !important;
    text-shadow: 0 2px 18px rgba(0, 0, 0, 0.45) !important;
}
.ph-welcome-title > span[id] > span,
.ph-welcome-name {
    color: #22d3ee !important;
    text-shadow: 0 0 24px rgba(34, 211, 238, 0.48) !important;
}
.ph-welcome-sub {
    font-size: 1.04rem !important;
    line-height: 1.62 !important;
    color: #dce7f5 !important;
    text-align: left !important;
    max-width: 580px !important;
    margin: 0 !important;
    text-shadow: 0 2px 12px rgba(0, 0, 0, 0.55) !important;
}
.st-key-ph_actions_row {
    margin-bottom: 1.8rem !important;
}
.st-key-ph_actions_row > div[data-testid="stHorizontalBlock"] {
    gap: 1.3rem !important;
    align-items: stretch !important;
}
.st-key-ph_actions_row [data-testid="stColumn"] {
    display: flex !important;
    flex-direction: column !important;
}
.st-key-ph_card_start,
.st-key-ph_card_dash {
    height: 100% !important;
    min-height: 238px !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
    gap: 1rem !important;
    padding: 1.65rem 1.75rem 1.55rem 1.75rem !important;
    border-radius: 18px !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease !important;
}
.st-key-ph_card_start {
    background: linear-gradient(150deg, rgba(10, 32, 74, 0.82) 0%, rgba(4, 16, 40, 0.86) 100%) !important;
    border: 1px solid rgba(34, 211, 238, 0.44) !important;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), 0 0 24px rgba(6, 182, 212, 0.14), inset 0 1px 0 rgba(186, 230, 253, 0.18) !important;
}
.st-key-ph_card_start:hover {
    transform: translateY(-4px) !important;
    border-color: rgba(34, 211, 238, 0.88) !important;
    box-shadow: 0 20px 46px rgba(0, 0, 0, 0.48), 0 0 32px rgba(6, 182, 212, 0.28), inset 0 1px 0 rgba(186, 230, 253, 0.26) !important;
}
.st-key-ph_card_dash {
    background: linear-gradient(150deg, rgba(22, 22, 68, 0.82) 0%, rgba(6, 14, 38, 0.86) 100%) !important;
    border: 1px solid rgba(129, 140, 248, 0.46) !important;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), 0 0 24px rgba(99, 102, 241, 0.14), inset 0 1px 0 rgba(196, 181, 253, 0.16) !important;
}
.st-key-ph_card_dash:hover {
    transform: translateY(-4px) !important;
    border-color: rgba(167, 139, 250, 0.9) !important;
    box-shadow: 0 20px 46px rgba(0, 0, 0, 0.48), 0 0 32px rgba(139, 92, 246, 0.28), inset 0 1px 0 rgba(221, 214, 254, 0.24) !important;
}
.ph-action-head {
    display: flex;
    align-items: center;
    gap: 0.9rem;
    margin-bottom: 0.7rem;
}
.ph-action-icon {
    width: 52px;
    height: 52px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.42);
    filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.35));
}
.ph-action-icon-purple {
    background: rgba(139, 92, 246, 0.16);
    border-color: rgba(167, 139, 250, 0.46);
    filter: drop-shadow(0 0 12px rgba(139, 92, 246, 0.36));
}
.ph-action-title {
    color: #ffffff;
    font-size: 1.32rem;
    font-weight: 800;
    line-height: 1.22;
    margin: 0;
    text-align: left;
}
.ph-action-desc {
    color: #cbd5e1 !important;
    font-size: 0.94rem !important;
    line-height: 1.58 !important;
    margin: 0 !important;
    text-align: left !important;
}
.st-key-ph_card_start .stButton,
.st-key-ph_card_dash .stButton {
    margin: 0 !important;
    width: 100% !important;
}
.st-key-ph_card_start button,
.st-key-ph_empty_cta button {
    background: linear-gradient(110deg, #2563EB 0%, #06B6D4 100%) !important;
    border: none !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    font-size: 0.96rem !important;
    letter-spacing: 0.02em !important;
    text-transform: none !important;
    min-height: 48px !important;
    height: 48px !important;
    width: 100% !important;
    max-width: none !important;
    box-shadow: 0 8px 24px rgba(6, 182, 212, 0.36) !important;
    transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease !important;
}
.st-key-ph_card_start button:hover,
.st-key-ph_empty_cta button:hover {
    filter: brightness(1.08) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 12px 30px rgba(6, 182, 212, 0.52) !important;
}
.st-key-ph_card_dash button {
    background: linear-gradient(110deg, rgba(79, 70, 229, 0.9) 0%, rgba(14, 165, 233, 0.92) 100%) !important;
    border: 1px solid rgba(196, 181, 253, 0.32) !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    font-size: 0.96rem !important;
    letter-spacing: 0.02em !important;
    text-transform: none !important;
    min-height: 48px !important;
    height: 48px !important;
    width: 100% !important;
    max-width: none !important;
    box-shadow: 0 8px 24px rgba(99, 102, 241, 0.34) !important;
    transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease !important;
}
.st-key-ph_card_dash button:hover {
    filter: brightness(1.08) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 12px 30px rgba(139, 92, 246, 0.5) !important;
}
.ph-sec-heading {
    font-size: 1.32rem !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.85rem 0 !important;
    letter-spacing: -0.01em !important;
    text-shadow: 0 2px 12px rgba(0, 0, 0, 0.45) !important;
}
.ph-sec-heading > span[id] {
    color: #ffffff !important;
}
.ph-sec-heading > span[id] > span {
    color: #22d3ee !important;
}
.ph-stats-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1.05rem;
    margin-bottom: 0.6rem;
}
.ph-stat-card {
    background: linear-gradient(155deg, rgba(8, 22, 54, 0.82) 0%, rgba(4, 14, 34, 0.86) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.32);
    border-radius: 16px;
    padding: 1.2rem 1.3rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
    text-align: left;
}
.ph-stat-card:hover {
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.78);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.22);
}
.ph-stat-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.6rem;
}
.ph-stat-label {
    color: #cbd5e1;
    font-size: 0.84rem;
    font-weight: 600;
}
.ph-stat-icon {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.28);
    display: flex;
    align-items: center;
    justify-content: center;
}
.ph-stat-value {
    color: #ffffff;
    font-size: 1.85rem;
    font-weight: 800;
    line-height: 1.1;
    letter-spacing: -0.02em;
}
.ph-stat-note {
    color: #94a3b8;
    font-size: 0.82rem;
    margin: 0.25rem 0 1.45rem 0;
    text-align: left;
}
.st-key-ph_recent_head {
    margin-top: 0.65rem !important;
    margin-bottom: 0.75rem !important;
}
.st-key-ph_view_all_wrap {
    display: flex !important;
    justify-content: flex-end !important;
    align-items: center !important;
    width: 100% !important;
}
.st-key-ph_view_all_wrap [data-testid="stElementContainer"],
.st-key-ph_view_all_wrap .stButton {
    width: auto !important;
    margin: 0 0 0 auto !important;
    display: flex !important;
    justify-content: flex-end !important;
}
.st-key-ph_view_all_wrap button {
    background: rgba(8, 22, 54, 0.74) !important;
    border: 1px solid rgba(56, 189, 248, 0.42) !important;
    border-radius: 999px !important;
    color: #e0f2fe !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
    min-height: 38px !important;
    height: 38px !important;
    padding: 0 1.2rem !important;
    margin: 0 0 0 auto !important;
    width: auto !important;
    white-space: nowrap !important;
    transition: all 0.22s ease !important;
}
.st-key-ph_view_all_wrap button:hover {
    background: rgba(14, 116, 144, 0.3) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 0 16px rgba(34, 211, 238, 0.25) !important;
}
.ph-recent-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1.05rem;
    margin-bottom: 1.65rem;
}
.ph-recent-card {
    background: linear-gradient(155deg, rgba(8, 22, 54, 0.82) 0%, rgba(4, 14, 34, 0.86) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.32);
    border-radius: 16px;
    padding: 1.25rem 1.35rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
}
.ph-recent-card:hover {
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.78);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.22);
}
.ph-rec-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
}
.ph-type-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}
.ph-type-hr {
    background: rgba(14, 165, 233, 0.2);
    border: 1px solid rgba(56, 189, 248, 0.5);
    color: #7dd3fc;
}
.ph-type-tech {
    background: rgba(99, 102, 241, 0.22);
    border: 1px solid rgba(129, 140, 248, 0.5);
    color: #c4b5fd;
}
.ph-rec-score {
    color: #22d3ee;
    font-size: 1rem;
    font-weight: 800;
}
.ph-rec-date {
    color: #94a3b8;
    font-size: 0.8rem;
}
.ph-rec-summary {
    color: #dce7f5;
    font-size: 0.85rem;
    line-height: 1.48;
    margin: 0;
}
.st-key-ph_empty_box {
    background: linear-gradient(150deg, rgba(8, 22, 54, 0.82) 0%, rgba(4, 14, 34, 0.86) 100%) !important;
    backdrop-filter: blur(16px) !important;
    -webkit-backdrop-filter: blur(16px) !important;
    border: 1px dashed rgba(56, 189, 248, 0.44) !important;
    border-radius: 16px !important;
    padding: 1.9rem 1.8rem !important;
    margin-bottom: 1.65rem !important;
    text-align: center !important;
    align-items: center !important;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.36) !important;
}
.ph-empty-title {
    color: #ffffff !important;
    font-size: 1.24rem !important;
    font-weight: 800 !important;
    text-align: center !important;
    width: 100% !important;
    margin: 0 0 0.35rem 0 !important;
}
.ph-empty-sub {
    color: #cbd5e1 !important;
    font-size: 0.94rem !important;
    margin: 0 auto 1rem auto !important;
    max-width: 520px !important;
    text-align: center !important;
}
.st-key-ph_empty_cta {
    width: 100% !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}
.st-key-ph_empty_cta .stButton {
    display: flex !important;
    justify-content: center !important;
    margin: 0 auto !important;
    width: 100% !important;
}
.st-key-ph_empty_cta button {
    width: auto !important;
    min-width: 220px !important;
    padding: 0 2rem !important;
    margin: 0 auto !important;
}
.ph-motiv-banner {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.15rem;
    padding: 1.55rem 2rem;
    border-radius: 20px;
    background: linear-gradient(120deg, rgba(10, 30, 72, 0.84) 0%, rgba(6, 18, 46, 0.84) 55%, rgba(14, 48, 92, 0.78) 100%);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(56, 189, 248, 0.44);
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), 0 0 28px rgba(6, 182, 212, 0.16), inset 0 1px 0 rgba(186, 230, 253, 0.18);
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
    margin-bottom: 0.5rem;
}
.ph-motiv-banner:hover {
    transform: translateY(-2px);
    border-color: rgba(34, 211, 238, 0.82);
    box-shadow: 0 20px 46px rgba(0, 0, 0, 0.48), 0 0 34px rgba(6, 182, 212, 0.26);
}
.ph-motiv-icon {
    flex-shrink: 0;
    filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.45));
}
.ph-motiv-title {
    color: #ffffff;
    font-size: clamp(1.22rem, 2.1vw, 1.55rem);
    font-weight: 800;
    margin: 0 0 0.22rem 0;
    text-align: left;
}
.ph-motiv-sub {
    color: #cbd5e1 !important;
    font-size: 0.94rem !important;
    margin: 0 !important;
    text-align: left !important;
}
@media (max-width: 980px) {
    .ph-stats-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .ph-recent-grid { grid-template-columns: 1fr; }
}
@media (max-width: 680px) {
    .ph-stats-grid { grid-template-columns: 1fr; }
    .ph-motiv-banner { flex-direction: column; text-align: center; }
    .ph-motiv-title, .ph-motiv-sub { text-align: center !important; }
    .st-key-ph_view_all_wrap, .st-key-ph_view_all_wrap .stButton { justify-content: flex-start !important; }
}
@media (prefers-reduced-motion: reduce) {
    .st-key-ph_card_start, .st-key-ph_card_dash, .ph-stat-card, .ph-recent-card, .ph-motiv-banner, .st-key-ph_card_start button, .st-key-ph_card_dash button {
        transition: none !important;
        transform: none !important;
    }
}
"""
        compact_home_css = "\n".join(line.strip() for line in raw_home_css.splitlines() if line.strip())
        st.markdown(f"<style>\n{compact_home_css}\n</style>\n<div id=\"home-bg-injector\"></div>", unsafe_allow_html=True)

        # Pull REAL user data exclusively via existing Phase 3/4/5 services
        current_user = get_current_user()
        raw_user_name = (current_user.get("name") or current_user.get("email") or "User") if current_user else "User"
        safe_user_name = html.escape(str(raw_user_name).strip() or "User")
        completed_sessions = get_completed_user_sessions()
        stats = calculate_overall_statistics(completed_sessions)
        recent_sessions = list(reversed(completed_sessions))[:3]

        # 1. PERSONALIZED WELCOME SECTION (balanced 2-column letting background video breathe on right)
        with st.container(key="ph_welcome_row"):
            col_welcome, _ = st.columns([1.45, 0.85], vertical_alignment="center")
            with col_welcome:
                st.markdown(
                    f"""<div class="ph-pill"><span>✨ Personal Interview Workspace</span></div>
<h1 class="ph-welcome-title">Welcome back, <span>{safe_user_name}!</span></h1>
<p class="ph-welcome-sub">Your next great interview starts here. Practise, analyse your performance, and keep improving.</p>""",
                    unsafe_allow_html=True,
                )

        # 2. MAIN ACTION CARDS
        with st.container(key="ph_actions_row"):
            col_start, col_dash = st.columns(2, gap="large", vertical_alignment="center")
            with col_start:
                with st.container(key="ph_card_start"):
                    st.markdown(
                        f"""<div class="ph-action-head"><div class="ph-action-icon">{_PH_START_ICON}</div><h2 class="ph-action-title">Start Interview</h2></div>
<p class="ph-action-desc">Practise HR and Technical interviews in an interactive environment and improve your interview skills with detailed feedback.</p>""",
                        unsafe_allow_html=True,
                    )
                    if st.button("Start Practising →", key="btn_hero_start_interview", type="primary", width="stretch"):
                        st.session_state.current_page = 'mode_selection'
                        scroll_to_top()
                        st.rerun()
            with col_dash:
                with st.container(key="ph_card_dash"):
                    st.markdown(
                        f"""<div class="ph-action-head"><div class="ph-action-icon ph-action-icon-purple">{_PH_DASH_ICON}</div><h2 class="ph-action-title">Personal Progress Dashboard</h2></div>
<p class="ph-action-desc">Explore your interview history, track score trends, compare previous attempts, and discover areas for improvement.</p>""",
                        unsafe_allow_html=True,
                    )
                    if st.button("View My Progress →", key="btn_open_progress_dashboard", type="secondary", width="stretch"):
                        st.session_state.current_page = 'progress_dashboard'
                        scroll_to_top()
                        st.rerun()

        # 3. YOUR PERFORMANCE AT A GLANCE (live SQLite stats via Phase 5 service)
        avg_val = stats.get("average_score")
        avg_display = f"{avg_val:.1f}/100" if avg_val is not None else "N/A"
        stats_cards_html = "".join(
            f'<div class="ph-stat-card">'
            f'<div class="ph-stat-top"><span class="ph-stat-label">{label}</span><span class="ph-stat-icon">{icon}</span></div>'
            f'<div class="ph-stat-value">{value}</div>'
            f'</div>'
            for label, value, icon in (
                ("Completed Interviews", stats["total_completed"], _PH_STAT_ICONS[0]),
                ("HR Interviews", stats["hr_count"], _PH_STAT_ICONS[1]),
                ("Technical Interviews", stats["technical_count"], _PH_STAT_ICONS[2]),
                ("Average Score", avg_display, _PH_STAT_ICONS[3]),
            )
        )
        stat_note = (
            "Your interview journey starts here!"
            if stats["total_completed"] == 0
            else f"Based on {stats['scored_count']} scored completed interview(s). NULL scores and incomplete sessions are excluded."
        )
        st.markdown(
            f"""<h2 class="ph-sec-heading">Your Performance <span>at a Glance</span></h2>
<div class="ph-stats-grid">{stats_cards_html}</div>
<div class="ph-stat-note">{stat_note}</div>""",
            unsafe_allow_html=True,
        )

        # 4. RECENT INTERVIEW ACTIVITY (3 newest completed records)
        with st.container(key="ph_recent_head"):
            col_rh, col_ra = st.columns([3.2, 1.3], vertical_alignment="center")
            with col_rh:
                st.markdown('<h2 class="ph-sec-heading" style="margin:0 !important;">Recent Interview <span>Activity</span></h2>', unsafe_allow_html=True)
            with col_ra:
                with st.container(key="ph_view_all_wrap"):
                    if st.button("View All History →", key="btn_view_all_history", type="secondary"):
                        st.session_state.current_page = 'progress_dashboard'
                        scroll_to_top()
                        st.rerun()

        if recent_sessions:
            rec_cards = []
            for s in recent_sessions:
                itype = str(s.get("interview_type") or "Interview")
                badge_cls = "ph-type-hr" if itype == "HR" else "ph-type-tech"
                date_str = html.escape(_format_display_date(s.get("interview_date")))
                raw_score = s.get("total_score")
                score_str = (
                    f"{float(raw_score):.1f}/100"
                    if raw_score is not None and not isinstance(raw_score, bool) and isinstance(raw_score, (int, float))
                    else "N/A"
                )
                summary_str = _format_summary_snippet(s.get("feedback_summary"))
                rec_cards.append(
                    f'<div class="ph-recent-card">'
                    f'<div class="ph-rec-top"><span class="ph-type-badge {badge_cls}">{html.escape(itype)}</span><span class="ph-rec-score">{score_str}</span></div>'
                    f'<div class="ph-rec-date">{date_str}</div>'
                    f'<p class="ph-rec-summary">{summary_str}</p>'
                    f'</div>'
                )
            st.markdown(f'<div class="ph-recent-grid">{"".join(rec_cards)}</div>', unsafe_allow_html=True)
        else:
            with st.container(key="ph_empty_box"):
                st.markdown(
                    """<div class="ph-empty-title">No interviews yet</div>
<p class="ph-empty-sub">Your first interview is waiting for you. Start practising and your recent activity will appear here.</p>""",
                    unsafe_allow_html=True,
                )
                with st.container(key="ph_empty_cta"):
                    if st.button("Start Interview →", key="btn_empty_start_interview", type="primary"):
                        st.session_state.current_page = 'mode_selection'
                        scroll_to_top()
                        st.rerun()

        # 5. MOTIVATIONAL BANNER
        st.markdown(
            f"""<div class="ph-motiv-banner">
<div class="ph-motiv-icon">{_PH_MOTIV_ICON}</div>
<div>
<div class="ph-motiv-title">Every Interview Makes You Better.</div>
<p class="ph-motiv-sub">Practise consistently. Learn from feedback. Grow with every attempt.</p>
</div>
</div>""",
            unsafe_allow_html=True,
        )

    elif st.session_state.current_tab == "About":
        # CSS specific to the About tab to turn st.columns into distinct glass cards
        st.markdown("""
        <style>
        div[data-testid="stColumns"], div[data-testid="stHorizontalBlock"] {
            background: linear-gradient(145deg, #0b1120, #0f172a) !important;
            border: 1px solid rgba(56, 189, 248, 0.15) !important;
            border-radius: 12px;
            padding: 24px 32px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3) !important;
            transition: all 0.3s ease;
            align-items: center;
        }

        div[data-testid="stColumns"]:has([class^="marker-"]), div[data-testid="stHorizontalBlock"]:has([class^="marker-"]) {
            margin-bottom: 14px !important;
        }

        div[data-testid="stColumns"]:has([class^="marker-"]):hover, div[data-testid="stHorizontalBlock"]:has([class^="marker-"]):hover {
            border: 1px solid rgba(56, 189, 248, 0.6) !important;
            box-shadow: 0 0 25px rgba(56, 189, 248, 0.15) !important;
            transform: translateY(-3px) !important;
        }

        .card-heading {
            font-size: 22px;
            font-weight: 600;
            color: #38bdf8;
            margin-bottom: 12px;
            text-align: left;
            font-family: sans-serif;
            letter-spacing: 0.5px;
        }

        /* Remove phantom Streamlit paragraph margins to equalize vertical padding */
        div[data-testid="stColumns"] p, div[data-testid="stHorizontalBlock"] p {
            margin-bottom: 0 !important;
            margin-top: 0 !important;
        }

        .card-text {
            color: #94a3b8;
            line-height: 1.6;
            font-size: 15px;
            text-align: left;
            margin: 0;
            max-width: 100%;
        }

        .card-icon {
            font-size: 80px;
            display: flex;
            align-items: center;
            justify-content: center;
            filter: drop-shadow(0 0 25px rgba(56, 189, 248, 0.5));
            text-shadow: 0 0 15px rgba(56, 189, 248, 0.3);
            margin: 0;
            line-height: 1;
        }
        </style>
        """, unsafe_allow_html=True)

        # ABOUT SECTION
        st.markdown("<h2 class='section-title' style='margin-top: 0; margin-bottom: 1.2rem;'>About InterviewSense AI</h2>", unsafe_allow_html=True)
        
        # BOX 1
        col1, col2 = st.columns([3, 1], gap="large")
        with col1:
            st.markdown("<div class='marker-1'></div><div class='card-heading'>Overview</div><div class='card-text'>InterviewSense AI is an intelligent interview simulation platform designed to evaluate communication skills, confidence, and behavioral responses in real-time. By leveraging webcam and speech analysis, it recreates realistic interview scenarios and delivers detailed, actionable feedback to help users improve their performance.</div>", unsafe_allow_html=True)
        with col2:
            st.markdown("""<div class='card-icon'>
            <svg viewBox="0 0 100 100" style="width: 120px; height: 120px;">
              <defs>
                <linearGradient id="robotGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#ffffff"/>
                  <stop offset="100%" stop-color="#38bdf8"/>
                </linearGradient>
                <filter id="robotGlow">
                  <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
              </defs>
              <circle cx="10" cy="30" r="1.5" fill="#38bdf8" filter="url(#robotGlow)"/>
              <circle cx="20" cy="80" r="1" fill="#38bdf8" filter="url(#robotGlow)"/>
              <circle cx="85" cy="25" r="1.5" fill="#38bdf8" filter="url(#robotGlow)"/>
              <circle cx="90" cy="70" r="1" fill="#38bdf8" filter="url(#robotGlow)"/>
              <rect x="48" y="15" width="4" height="15" fill="#38bdf8"/>
              <circle cx="50" cy="15" r="5" fill="#a5f3fc" filter="url(#robotGlow)"/>
              <rect x="15" y="45" width="12" height="24" rx="6" fill="#38bdf8"/>
              <rect x="73" y="45" width="12" height="24" rx="6" fill="#38bdf8"/>
              <rect x="22" y="30" width="56" height="44" rx="22" fill="url(#robotGrad)"/>
              <rect x="28" y="38" width="44" height="28" rx="14" fill="#0f172a"/>
              <path d="M 36 48 Q 40 43 44 48" stroke="#a5f3fc" stroke-width="3" fill="none" stroke-linecap="round" filter="url(#robotGlow)"/>
              <path d="M 56 48 Q 60 43 64 48" stroke="#a5f3fc" stroke-width="3" fill="none" stroke-linecap="round" filter="url(#robotGlow)"/>
              <path d="M 43 55 Q 50 60 57 55" stroke="#a5f3fc" stroke-width="3" fill="none" stroke-linecap="round" filter="url(#robotGlow)"/>
            </svg>
            </div>""", unsafe_allow_html=True)
            
        # Spacing handled cleanly via card margins
        
        # BOX 2
        col1, col2 = st.columns([1, 3], gap="large")
        with col1:
            st.markdown("""<div class='card-icon'>
            <svg viewBox="0 0 100 100" style="width: 120px; height: 120px;">
              <defs>
                <filter id="eyeGlow">
                  <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
                <filter id="strongGlow">
                  <feGaussianBlur stdDeviation="4" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
                <linearGradient id="eyeGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#0ea5e9"/>
                  <stop offset="100%" stop-color="#1e3a8a"/>
                </linearGradient>
              </defs>
              <circle cx="15" cy="40" r="1" fill="#38bdf8" filter="url(#eyeGlow)"/>
              <circle cx="85" cy="60" r="1.5" fill="#38bdf8" filter="url(#eyeGlow)"/>
              <circle cx="25" cy="85" r="1" fill="#38bdf8" filter="url(#eyeGlow)"/>
              <path d="M 30 20 L 20 20 L 20 30" stroke="#38bdf8" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#eyeGlow)"/>
              <path d="M 70 20 L 80 20 L 80 30" stroke="#38bdf8" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#eyeGlow)"/>
              <path d="M 30 80 L 20 80 L 20 70" stroke="#38bdf8" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#eyeGlow)"/>
              <path d="M 70 80 L 80 80 L 80 70" stroke="#38bdf8" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#eyeGlow)"/>
              <path d="M 15 50 Q 50 15 85 50 Q 50 85 15 50" fill="#1e293b"/>
              <path d="M 15 50 Q 50 15 85 50 Q 50 85 15 50" fill="url(#eyeGrad)"/>
              <circle cx="50" cy="50" r="18" fill="#bae6fd" filter="url(#strongGlow)"/>
              <circle cx="50" cy="50" r="14" fill="#0284c7"/>
              <circle cx="50" cy="50" r="8" fill="#0f172a"/>
              <circle cx="52" cy="48" r="3" fill="#ffffff" filter="url(#eyeGlow)"/>
            </svg>
            </div>""", unsafe_allow_html=True)
        with col2:
            st.markdown("<div class='marker-2'></div><div class='card-heading'>Behavior Analysis</div><div class='card-text'>The system dynamically analyzes user responses through video and audio inputs, capturing key behavioral cues such as facial expressions, tone, and speaking patterns. Using AI-driven models, it evaluates performance instantly and provides structured feedback to guide improvement step by step.</div>", unsafe_allow_html=True)
            
        # Spacing handled cleanly via card margins
        
        # BOX 3
        col1, col2 = st.columns([3, 1], gap="large")
        with col1:
            st.markdown("<div class='marker-3'></div><div class='card-heading'>Key Features</div><div class='card-text'>InterviewSense AI offers a range of powerful features including real-time feedback, confidence analysis, communication scoring, and performance tracking. These features work together to give users a complete understanding of their strengths and areas that need improvement.</div>", unsafe_allow_html=True)
        with col2:
            st.markdown("""<div class='card-icon'>
            <svg viewBox="0 0 100 100" style="width: 120px; height: 120px;">
              <defs>
                <filter id="barGlow">
                  <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
                <linearGradient id="greenGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#4ade80"/>
                  <stop offset="100%" stop-color="#166534"/>
                </linearGradient>
                <linearGradient id="blueGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#38bdf8"/>
                  <stop offset="100%" stop-color="#1e3a8a"/>
                </linearGradient>
                <linearGradient id="purpleGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#c084fc"/>
                  <stop offset="100%" stop-color="#6b21a8"/>
                </linearGradient>
              </defs>
              <circle cx="15" cy="50" r="1" fill="#c084fc" filter="url(#barGlow)"/>
              <circle cx="85" cy="30" r="1.5" fill="#38bdf8" filter="url(#barGlow)"/>
              <rect x="20" y="20" width="60" height="60" rx="12" fill="#1e293b" stroke="#334155" stroke-width="2"/>
              <rect x="30" y="45" width="10" height="25" rx="3" fill="url(#greenGrad)" filter="url(#barGlow)"/>
              <rect x="45" y="30" width="10" height="40" rx="3" fill="url(#blueGrad)" filter="url(#barGlow)"/>
              <rect x="60" y="40" width="10" height="30" rx="3" fill="url(#purpleGrad)" filter="url(#barGlow)"/>
            </svg>
            </div>""", unsafe_allow_html=True)
        
        # Spacing handled cleanly via card margins
        
        # BOX 4
        col1, col2 = st.columns([1, 3], gap="large")
        with col1:
            st.markdown("""<div class='card-icon'>
            <svg viewBox="0 0 100 100" style="width: 120px; height: 120px;">
              <defs>
                <filter id="rocketGlow">
                  <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
                <linearGradient id="rocketBody" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stop-color="#ffffff"/>
                  <stop offset="100%" stop-color="#94a3b8"/>
                </linearGradient>
                <linearGradient id="flameGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stop-color="#fef08a"/>
                  <stop offset="100%" stop-color="#f97316"/>
                </linearGradient>
              </defs>
              <circle cx="20" cy="20" r="1.5" fill="#38bdf8" filter="url(#rocketGlow)"/>
              <circle cx="80" cy="80" r="1" fill="#f97316" filter="url(#rocketGlow)"/>
              <g transform="translate(50, 50) rotate(45) translate(-50, -50)">
                <path d="M 40 80 Q 50 100 60 80 Q 50 85 40 80" fill="url(#flameGrad)" filter="url(#rocketGlow)"/>
                <path d="M 35 60 L 25 75 L 35 70 Z" fill="#ef4444"/>
                <path d="M 65 60 L 75 75 L 65 70 Z" fill="#ef4444"/>
                <path d="M 50 10 Q 30 30 35 70 L 65 70 Q 70 30 50 10" fill="url(#rocketBody)"/>
                <circle cx="50" cy="45" r="8" fill="#1e293b" stroke="#38bdf8" stroke-width="2"/>
                <circle cx="50" cy="45" r="5" fill="#38bdf8" filter="url(#rocketGlow)"/>
              </g>
            </svg>
            </div>""", unsafe_allow_html=True)
        with col2:
            st.markdown("<div class='marker-4'></div><div class='card-heading'>Interview Practice</div><div class='card-text'>Practicing interviews in a simulated environment helps reduce anxiety and builds confidence. By identifying common mistakes and improving communication skills, users can approach real interviews with clarity, preparation, and a stronger presence.</div>", unsafe_allow_html=True)
        
        # Spacing handled cleanly via card margins
        
        # BOX 5
        col1, col2 = st.columns([3, 1], gap="large")
        with col1:
            st.markdown("<div class='marker-5'></div><div class='card-heading'>Continuous Growth</div><div class='card-text'>InterviewSense AI is not just a tool, but a learning companion that evolves with you. With continuous feedback and insights, it empowers users to grow consistently, refine their skills, and achieve success in competitive interview environments.</div>", unsafe_allow_html=True)
        with col2:
            st.markdown("""<div class='card-icon'>
            <svg viewBox="0 0 100 100" style="width: 120px; height: 120px;">
              <defs>
                <filter id="plantGlow">
                  <feGaussianBlur stdDeviation="3" result="coloredBlur"/>
                  <feMerge>
                    <feMergeNode in="coloredBlur"/>
                    <feMergeNode in="SourceGraphic"/>
                  </feMerge>
                </filter>
                <linearGradient id="leafGrad" x1="0%" y1="100%" x2="100%" y2="0%">
                  <stop offset="0%" stop-color="#22c55e"/>
                  <stop offset="100%" stop-color="#86efac"/>
                </linearGradient>
                <linearGradient id="potGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                  <stop offset="0%" stop-color="#1e293b"/>
                  <stop offset="100%" stop-color="#0f172a"/>
                </linearGradient>
              </defs>
              <circle cx="20" cy="50" r="1" fill="#4ade80" filter="url(#plantGlow)"/>
              <circle cx="80" cy="40" r="1.5" fill="#4ade80" filter="url(#plantGlow)"/>
              <circle cx="30" cy="80" r="1" fill="#38bdf8" filter="url(#plantGlow)"/>
              <path d="M 50 65 Q 20 60 25 35 Q 40 30 50 65" fill="url(#leafGrad)" filter="url(#plantGlow)"/>
              <path d="M 50 65 Q 80 50 75 25 Q 60 20 50 65" fill="url(#leafGrad)" filter="url(#plantGlow)"/>
              <path d="M 50 65 L 50 75" stroke="#22c55e" stroke-width="3" fill="none"/>
              <rect x="35" y="75" width="30" height="10" rx="3" fill="url(#potGrad)"/>
              <rect x="40" y="85" width="20" height="5" rx="2" fill="#38bdf8" filter="url(#plantGlow)"/>
            </svg>
            </div>""", unsafe_allow_html=True)

    elif st.session_state.current_tab == "Features":
        # FEATURES SECTION
        st.markdown("""
            <div class="page-section">
                <div class="section-title">Platform Features</div>
                <div class="features-grid">
                    <div class="feature-card">
                        <div class="feature-icon">👁️</div>
                        <div class="feature-title">Core AI Analysis</div>
                        <div class="feature-desc">Real-time behavior analysis, eye contact detection, and confidence tracking.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">🎙️</div>
                        <div class="feature-title">Speech & Communication</div>
                        <div class="feature-desc">Speech recognition, fluency analysis, and filler word detection.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">⏱️</div>
                        <div class="feature-title">Interview Simulation</div>
                        <div class="feature-desc">Automatic question flow, dynamic timers, and real interview environment.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">📊</div>
                        <div class="feature-title">Smart Feedback</div>
                        <div class="feature-desc">Performance scoring, detailed actionable feedback, and speech validation.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">⚡</div>
                        <div class="feature-title">UX Enhancements</div>
                        <div class="feature-desc">Continuous camera tracking, smooth transitions, and progress indicators.</div>
                    </div>
                    <!-- 3 NEW CARDS -->
                    <div class="feature-card">
                        <div class="feature-icon">👀</div>
                        <div class="feature-title">Eye Contact Tracking</div>
                        <div class="feature-desc">Advanced analysis of screen engagement to ensure realistic interactions.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">🎭</div>
                        <div class="feature-title">Emotion Detection</div>
                        <div class="feature-desc">Tracks facial expressions to determine nervousness and confidence.</div>
                    </div>
                    <div class="feature-card">
                        <div class="feature-icon">📈</div>
                        <div class="feature-title">Performance Analytics</div>
                        <div class="feature-desc">A comprehensive final dashboard highlighting strengths and weaknesses.</div>
                    </div>
                </div>
            </div>
        """, unsafe_allow_html=True)

    elif st.session_state.current_tab == "Guidelines":
        # GUIDELINES SECTION - CLEAN RAW HTML (NO CODE BLOCK INTERPRETATION)
        st.markdown('''<div class="page-section" style="max-width: 1200px; margin: 0 auto;">
<div style="text-align: center; margin-bottom: 2.5rem;">
<h2 class="section-title" style="margin-bottom: 0.5rem;">Interview Guidelines &amp; Best Practices</h2>
<p style="color: #94a3b8; font-size: 1.1rem; max-width: 800px; margin: 0 auto; line-height: 1.6;">Master your technical and behavioral interviews with InterviewSense AI. Follow these structured guidelines, operational workflows, and proven frameworks to maximize your score and interview readiness.</p>
</div>
<div class="guidelines-grid">
<div class="guideline-card">
<span class="guideline-badge">Modes &amp; Selection</span>
<div class="guideline-title">🎯 1. Interview Modes</div>
<ul class="guideline-points">
<li><strong>Mock HR Interview:</strong> Behavioral simulation evaluating soft skills, communication clarity, situational answers (STAR method), and interpersonal presence.</li>
<li><strong>Technical Interview:</strong> Real-time technical assessment measuring conceptual depth, system architecture, problem-solving, and domain terminology.</li>
<li><strong>Targeted Preparation:</strong> Select the mode matching your upcoming interview requirements or alternate between both for complete readiness.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Configuration</span>
<div class="guideline-title">⚙️ 2. Domain &amp; Skill Setup</div>
<ul class="guideline-points">
<li><strong>Engineering Domains:</strong> Choose from 10+ core domains including Frontend, Backend, AI/ML, DevOps, Cloud Architecture, and Data Engineering.</li>
<li><strong>Skill Targeting:</strong> Toggle key skills (Python, Docker, React, PyTorch, Kubernetes) to customize the question pool to your expertise.</li>
<li><strong>Difficulty &amp; Length:</strong> Set your target seniority level (Beginner, Intermediate, Advanced) and select 3 to 10 questions for tailored interview duration.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Pre-Interview</span>
<div class="guideline-title">🎙️ 3. Hardware &amp; Environment</div>
<ul class="guideline-points">
<li><strong>Camera Positioning:</strong> Center your webcam at eye level with balanced front lighting. Avoid strong backlights or dark shadows across your face.</li>
<li><strong>Microphone Setup:</strong> Use a stable USB or headset microphone in a quiet room free of echo, background music, or keyboard clicks.</li>
<li><strong>Permission Check:</strong> Grant browser camera and mic access when prompted. The setup screen provides instant hardware verification before starting.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Execution</span>
<div class="guideline-title">⏱️ 4. Technical Flow &amp; Timers</div>
<ul class="guideline-points">
<li><strong>Question Playback:</strong> The AI speaks each question aloud using text-to-speech. Listen carefully without speaking during playback.</li>
<li><strong>3-Second Countdown:</strong> A visible 3-second preparation countdown (3... 2... 1...) appears immediately after question audio finishes.</li>
<li><strong>Automatic Camera &amp; Mic:</strong> Hardware activates automatically at countdown zero — no manual click required.</li>
<li><strong>Fixed 15-Second Recording:</strong> Deliver a concise, focused answer within the fixed 15-second response window. Recording stops automatically.</li>
<li><strong>Seamless Progression:</strong> Your audio and visual frames are preserved, and the system automatically advances to the subsequent question.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Framework</span>
<div class="guideline-title">💡 5. Answering Framework (DMET)</div>
<ul class="guideline-points">
<li><strong>Definition (D):</strong> Begin with a crisp, 1-sentence formal definition of the concept or pattern.</li>
<li><strong>Mechanics (M):</strong> Explain how it works internally — data structures, control flow, memory layout, or architectural components.</li>
<li><strong>Example (E):</strong> Reference a concrete production use case, code pattern, or real-world system scenario.</li>
<li><strong>Trade-offs (T):</strong> Highlight computational complexity, edge cases, scalability bottlenecks, or alternative design approaches.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Review &amp; Polish</span>
<div class="guideline-title">📝 6. Speech Capture &amp; Review</div>
<ul class="guideline-points">
<li><strong>Technical STT Engine:</strong> Speech recognition incorporates engineering domain dictionaries to reliably capture specialized terminology.</li>
<li><strong>Submission Review Screen:</strong> After completing all questions, you are directed to a dedicated review page displaying your transcribed responses.</li>
<li><strong>Transcript Editing:</strong> Review and refine any speech-to-text transcript before final AI submission to ensure your answers accurately reflect your intent.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Evaluation</span>
<div class="guideline-title">📊 7. 100-Point Scoring Rubric</div>
<ul class="guideline-points">
<li><strong>Technical Accuracy &amp; Depth (30 pts):</strong> Factual correctness, precision of concepts, and domain mastery.</li>
<li><strong>Completeness &amp; Trade-offs (25 pts):</strong> Coverage of edge cases, architectural trade-offs, and system constraints.</li>
<li><strong>Communication &amp; Terminology (20 pts):</strong> Articulation, concise phrasing, and appropriate use of technical vocabulary.</li>
<li><strong>Problem-Solving Structure (15 pts):</strong> Methodical breakdown, structured reasoning, and logical progression.</li>
<li><strong>Visual Presence (10 pts):</strong> Camera engagement, consistent posture, and professional composure.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Ethics &amp; Privacy</span>
<div class="guideline-title">👁️ 8. Visual Telemetry &amp; Privacy</div>
<ul class="guideline-points">
<li><strong>Engagement Tracking:</strong> OpenCV and MediaPipe estimate face presence and camera-facing gaze to provide constructive engagement metrics.</li>
<li><strong>Posture Estimation:</strong> Head pose orientation and upper-body posture are measured to encourage confident, upright presence.</li>
<li><strong>100% In-Memory Processing:</strong> Camera frames and audio streams are processed in temporary session memory and are never uploaded, sold, or stored permanently.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Reporting</span>
<div class="guideline-title">📑 9. Analytics &amp; PDF Export</div>
<ul class="guideline-points">
<li><strong>Multi-Dimensional Dashboards:</strong> View overall score gauges, performance tiers, category radars, and per-question rubrics.</li>
<li><strong>Detailed Question Feedback:</strong> Inspect model answers, key strengths, and specific areas for technical growth for every answered question.</li>
<li><strong>One-Click PDF Report:</strong> Generate and download a formatted interview evaluation report for offline progress tracking and interview logs.</li>
</ul>
</div>
<div class="guideline-card">
<span class="guideline-badge">Troubleshooting</span>
<div class="guideline-title">🛠️ 10. Troubleshooting &amp; Support</div>
<ul class="guideline-points">
<li><strong>Camera Access Denied:</strong> Ensure no other application (Zoom, Teams) is using the webcam, and confirm browser permissions are allowed.</li>
<li><strong>Microphone Recognition:</strong> Speak at an even pace and conversational volume; avoid long silence at the beginning of the 15-second window.</li>
<li><strong>Navigation &amp; Scroll:</strong> Click any navbar tab (Home, About, Features, Guidelines) to instantly jump to that section at the top of the page.</li>
</ul>
</div>
</div>
<div style="text-align: center; margin-top: 3rem; margin-bottom: 1.5rem;">
<div style="display: inline-block; background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 12px; padding: 1.25rem 2.5rem;">
<span style="color: #38bdf8; font-size: 1.1rem; font-weight: 700;">Ready to put these guidelines into action?</span>
<div style="color: #94a3b8; font-size: 0.95rem; margin-top: 0.4rem;">Click "Home" on the navigation bar above and press "Start Interview" to begin.</div>
</div>
</div>
</div>''', unsafe_allow_html=True)

