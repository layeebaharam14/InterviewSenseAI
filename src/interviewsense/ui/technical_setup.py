import streamlit as st
import streamlit.components.v1 as components
import cv2
import time
import threading
import speech_recognition as sr
import re
import uuid
from datetime import datetime

from src.interviewsense.utils.styling import scroll_to_top, apply_css, speak_question, render_html
from src.interviewsense.analysis.video_analysis import (
    aggregate_video_analysis,
    analyze_technical_question_frames,
    calculate_overall_visual_analysis,
)
from src.interviewsense.analysis.audio_analysis import analyze_audio_behavior
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.core.insights import generate_feedback
from src.interviewsense.data.technical_questions import generate_technical_questions
from src.interviewsense.services.gemini_questions import generate_technical_questions_with_fallback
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

from src.interviewsense.auth import get_current_user

# Local helpers (shared across UI modules via app_helpers)
from src.interviewsense.ui.media_permissions import reset_permission_state
from src.interviewsense.core.app_helpers import (
    QUESTION_POOL,
    TECHNICAL_DOMAIN_SKILLS,
    get_question_duration,
    get_technical_question_duration,
    get_camera,
    record_and_transcribe,
    record_technical_voice_answer,
    save_current_technical_answer,
)


def render_technical_setup_page():
    """Renders the Step 2 Technical Interview Domain and Skill Setup Page."""
    if st.session_state.get('current_page') != 'technical_setup':
        return

    st.markdown('<div id="technical-setup-page"></div>', unsafe_allow_html=True)

    # Navigation buttons
    col_nav1, _ = st.columns([1.2, 4.8])
    with col_nav1:
        if st.button("← Back to Modes", key="back_to_modes_btn", type="secondary"):
            st.session_state.current_page = 'mode_selection'
            scroll_to_top()
            st.rerun()
            return

    st.title("⚙️ Configure Your Technical Interview")
    st.markdown(
        '<p class="technical-setup-subtitle">Choose your domain, skills, difficulty and number of questions to generate a personalized technical interview.</p>',
        unsafe_allow_html=True,
    )

    # Scoped styling for setup elements and skill chips
    st.markdown("""
    <div id="technical-setup-style-marker"></div>
    <style>
    div[data-testid="stElementContainer"]:has(#technical-setup-page),
    div[data-testid="stElementContainer"]:has(#technical-setup-style-marker) {
        display: none !important;
    }
    body:has(#technical-setup-page) .main .block-container,
    body:has(#technical-setup-page) [data-testid="stMainBlockContainer"] {
        padding-top: 0.2rem !important;
    }
    body:has(#technical-setup-page) [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
        gap: 0 !important;
    }
    body:has(#technical-setup-page) [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(.st-key-page_view_technical_setup) {
        margin-top: 0.4rem !important;
    }
    #technical-setup-page {
        display: none !important;
    }
    body:has(#technical-setup-page) h1 {
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        margin-bottom: 0.2rem !important;
    }
    body:has(#technical-setup-page) .technical-setup-subtitle {
        color: #cbd5e1 !important;
        font-size: 0.95rem !important;
        line-height: 1.45 !important;
        margin: 0 auto 0.65rem !important;
        text-align: center !important;
        max-width: 720px !important;
    }
    body:has(#technical-setup-page) div[data-testid="stVerticalBlockBorderWrapper"] {
        padding: 12px 16px !important;
        margin-bottom: 11px !important;
    }
    .setup-step-header {
        color: #f8fafc;
        font-size: 1.05rem;
        font-weight: 700;
        margin-bottom: 5px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .skill-chip {
        display: inline-block;
        background: rgba(56, 189, 248, 0.15);
        color: #e0f2fe;
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
        margin: 4px 4px 4px 0;
    }
    body:has(#technical-setup-page) [data-testid="stTextInput"] input:disabled {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        opacity: 1 !important;
        background: rgba(4, 12, 32, 0.82) !important;
        border-color: rgba(56, 189, 248, 0.58) !important;
    }
    body:has(#technical-setup-page) [data-testid="stSelectbox"] [role="combobox"] {
        min-height: 42px !important;
        border-radius: 10px !important;
    }
    body:has(#technical-setup-page) .react-aria-Popover:not(:has(.pm-card-root)),
    body:has(#technical-setup-page) .react-aria-ListBox,
    body:has(#technical-setup-page) div[data-baseweb="popover"]:has([role="listbox"]),
    body:has(#technical-setup-page) [data-testid="stSelectboxVirtualDropdown"],
    body:has(#technical-setup-page) div[role="listbox"] {
        color: #f8fafc !important;
        background: #07142c !important;
        border: 1px solid rgba(56, 189, 248, 0.5) !important;
        border-radius: 10px !important;
        box-shadow: 0 14px 34px rgba(0, 0, 0, 0.55) !important;
    }
    body:has(#technical-setup-page) .react-aria-ListBoxItem,
    body:has(#technical-setup-page) div[role="listbox"] [role="option"],
    body:has(#technical-setup-page) [data-testid="stSelectboxVirtualDropdown"] [role="option"] {
        color: #e2e8f0 !important;
        background: transparent !important;
    }
    body:has(#technical-setup-page) .react-aria-ListBoxItem:hover,
    body:has(#technical-setup-page) .react-aria-ListBoxItem[data-hovered],
    body:has(#technical-setup-page) .react-aria-ListBoxItem[data-focused],
    body:has(#technical-setup-page) .react-aria-ListBoxItem[aria-selected="true"],
    body:has(#technical-setup-page) div[role="listbox"] [role="option"]:hover,
    body:has(#technical-setup-page) div[role="listbox"] [role="option"][aria-selected="true"],
    body:has(#technical-setup-page) div[role="listbox"] [role="option"][aria-highlighted="true"],
    body:has(#technical-setup-page) [data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover,
    body:has(#technical-setup-page) [data-testid="stSelectboxVirtualDropdown"] [role="option"][aria-selected="true"] {
        color: #ffffff !important;
        background: rgba(14, 116, 184, 0.48) !important;
    }
    .selected-summary-box {
        background: rgba(15, 23, 42, 0.7);
        border: 1px dashed rgba(56, 189, 248, 0.35);
        border-radius: 10px;
        padding: 14px 16px;
        margin-top: 14px;
    }
    </style>
    """, unsafe_allow_html=True)

    # CANDIDATE PROFILE SECTION
    current_user = get_current_user()
    candidate_name = str(current_user.get("name") or "").strip() if current_user else ""
    st.session_state.candidate_name = candidate_name
    st.session_state["candidate_name_setup_input"] = candidate_name

    with st.container(border=True):
        col_name_info, col_name_value = st.columns([1, 1.4], vertical_alignment="center")
        with col_name_info:
            st.markdown('<div class="setup-step-header">👤 Your Name</div>', unsafe_allow_html=True)
            st.caption("Automatically fetched from your account.")
        with col_name_value:
            st.text_input(
                "Your Name",
                key="candidate_name_setup_input",
                label_visibility="collapsed",
                disabled=True,
            )

    # SECTION 1: DOMAIN SELECTION
    with st.container(border=True):
        col_domain_info, col_domain_value = st.columns([1, 1.2], vertical_alignment="center")
        with col_domain_info:
            st.markdown('<div class="setup-step-header">📌 1. Select Your Technical Domain</div>', unsafe_allow_html=True)
            st.caption("Select the primary programming language or computer science domain for your interview.")

        domain_list = list(TECHNICAL_DOMAIN_SKILLS.keys())
        current_domain_idx = (
            domain_list.index(st.session_state.technical_domain)
            if st.session_state.technical_domain in domain_list
            else None
        )

        with col_domain_value:
            selected_domain = st.selectbox(
                "Technical Domain",
                options=domain_list,
                index=current_domain_idx,
                placeholder="Select your domain",
                key="tech_domain_select",
                label_visibility="collapsed"
            )

        # Detect domain change and reset skills
        if selected_domain != st.session_state.previous_technical_domain:
            st.session_state.technical_domain = selected_domain
            st.session_state.previous_technical_domain = selected_domain
            st.session_state.technical_skills = []
            for k in list(st.session_state.keys()):
                if k.startswith("skill_chk_"):
                    del st.session_state[k]

    # SECTION 2: SKILL SELECTION
    with st.container(border=True):
        domain_label = f" ({st.session_state.technical_domain})" if st.session_state.technical_domain else ""
        st.markdown(f'<div class="setup-step-header">🎯 2. Select Your Skills{domain_label}</div>', unsafe_allow_html=True)

        if st.session_state.technical_domain and st.session_state.technical_domain in TECHNICAL_DOMAIN_SKILLS:
            available_skills = TECHNICAL_DOMAIN_SKILLS[st.session_state.technical_domain]
            st.caption(f"Select one or more topics for {st.session_state.technical_domain}. When you switch domains, skill selections automatically reset.")

            # Select All / Clear Selection Controls
            col_s1, col_s2, _ = st.columns([1, 1.2, 2.5])
            with col_s1:
                if st.button("✓ Select All", key="btn_select_all_skills", type="secondary"):
                    st.session_state.technical_skills = list(available_skills)
                    for s in available_skills:
                        st.session_state[f"skill_chk_{st.session_state.technical_domain}_{s}"] = True
            with col_s2:
                if st.button("✕ Clear Selection", key="btn_clear_skills", type="secondary"):
                    st.session_state.technical_skills = []
                    for s in available_skills:
                        st.session_state[f"skill_chk_{st.session_state.technical_domain}_{s}"] = False

            # Dynamic Checkboxes in 2 Columns
            col_left, col_right = st.columns(2)
            selected_now = []

            for idx, skill in enumerate(available_skills):
                target_col = col_left if (idx % 2 == 0) else col_right
                chk_key = f"skill_chk_{st.session_state.technical_domain}_{skill}"
                if chk_key not in st.session_state:
                    st.session_state[chk_key] = (skill in st.session_state.technical_skills)

                checked = target_col.checkbox(
                    skill,
                    key=chk_key
                )
                if checked:
                    selected_now.append(skill)

            # Keep session state updated with user's interactive selections
            st.session_state.technical_skills = selected_now

            # Clear display of selected skills
            if st.session_state.technical_skills:
                chips_markup = "".join([f'<span class="skill-chip">{s}</span>' for s in st.session_state.technical_skills])
                render_html(f"""
                <div class="selected-summary-box">
                    <div style="font-size: 0.85rem; color: #38bdf8; font-weight: 700; margin-bottom: 6px;">
                        ACTIVE TOPICS ({len(st.session_state.technical_skills)} SELECTED):
                    </div>
                    <div>{chips_markup}</div>
                </div>
                """)
            else:
                st.warning("⚠️ Please select at least one skill to enable generating the technical interview.")
        else:
            st.info("ℹ️ Please select your technical domain above to view and select relevant skills.")

    # SECTION 3 & 4: DIFFICULTY AND QUESTION COUNT
    col_d, col_q = st.columns(2, gap="large")

    with col_d:
        with st.container(border=True):
            st.markdown('<div class="setup-step-header">📊 3. Interview Difficulty</div>', unsafe_allow_html=True)
            st.caption("Select the question challenge level.")

            difficulty_options = ["Beginner", "Intermediate", "Advanced"]
            diff_idx = (
                difficulty_options.index(st.session_state.technical_difficulty)
                if st.session_state.technical_difficulty in difficulty_options
                else None
            )

            selected_diff = st.selectbox(
                "Difficulty Level",
                options=difficulty_options,
                index=diff_idx,
                placeholder="Select interview difficulty",
                key="tech_diff_select",
                label_visibility="collapsed"
            )
            st.session_state.technical_difficulty = selected_diff

    with col_q:
        with st.container(border=True):
            st.markdown('<div class="setup-step-header">🔢 4. Number of Questions</div>', unsafe_allow_html=True)
            st.caption("Select the total question length.")

            question_count_options = ["3 Questions", "5 Questions", "10 Questions", "15 Questions"]
            count_idx = (
                question_count_options.index(st.session_state.technical_num_questions)
                if st.session_state.technical_num_questions in question_count_options
                else None
            )

            selected_count = st.selectbox(
                "Questions Count",
                options=question_count_options,
                index=count_idx,
                placeholder="Select number of questions",
                key="tech_num_q_select",
                label_visibility="collapsed"
            )
            st.session_state.technical_num_questions = selected_count

    # Display persistent generation error (with retry) from an unsuccessful API attempt
    gen_error = st.session_state.get("technical_generation_error")
    if gen_error:
        st.error(f"⚠️ {gen_error}")

    # SECTION 5: GENERATE TECHNICAL INTERVIEW BUTTON WITH VALIDATION & GENERATION ENGINE
    gen_clicked = st.button("🚀 Generate Technical Interview", key="btn_generate_tech_interview", type="primary", use_container_width=True)
    retry_clicked = False
    if gen_error:
        retry_clicked = st.button("🔄 Retry Question Generation", key="btn_retry_tech_generation", type="secondary", use_container_width=True)

    if gen_clicked or retry_clicked:
        # Validations
        if not st.session_state.technical_domain:
            st.error("Please select a technical domain.")
        elif not st.session_state.technical_skills:
            st.error("⚠️ Please select at least one skill before proceeding to generate the technical interview.")
        elif not st.session_state.technical_difficulty:
            st.error("Please select an interview difficulty.")
        elif not st.session_state.technical_num_questions:
            st.error("Please select the number of questions.")
        else:
            # Parse requested question count
            try:
                num_q = int(str(st.session_state.technical_num_questions).split()[0])
            except Exception:
                num_q = 5

            with st.spinner(f"✨ Generating {num_q} tailored {st.session_state.technical_difficulty} questions for {st.session_state.technical_domain}..."):
                gen_result = generate_technical_questions_with_fallback(
                    domain=st.session_state.technical_domain,
                    skills=st.session_state.technical_skills,
                    difficulty=st.session_state.technical_difficulty,
                    num_questions=num_q,
                )

            if not gen_result.questions:
                st.session_state.technical_generation_error = (
                    gen_result.error_message
                    or "Unable to generate questions matching the selected criteria. Please retry."
                )
                st.rerun()
                return
            else:
                st.session_state.technical_generation_error = None
                st.session_state.technical_questions = gen_result.questions
                st.session_state.technical_question_source = gen_result.source
                st.session_state.technical_question_model = gen_result.model
                st.session_state.technical_generation_notice = (
                    gen_result.error_message
                    if gen_result.fallback_used
                    else gen_result.source_label
                )
                st.session_state.technical_question_index = 0
                st.session_state.technical_interview_stage = "QUESTION_DISPLAY"
                st.session_state.technical_answers = {}
                st.session_state.technical_frames = {}
                st.session_state.technical_video_results = {}
                st.session_state.technical_audio_results = {}
                st.session_state.technical_interview_completed = False
                st.session_state.technical_interview_submitted = False
                st.session_state.confirm_end_technical = False
                st.session_state.confirm_submit_technical = False
                st.session_state.technical_evaluation_results = None
                st.session_state.technical_overall_score = 0
                st.session_state.technical_performance_level = "Needs Improvement"
                st.session_state.technical_evaluation_completed = False
                st.session_state.technical_hardware_verified = False
                reset_permission_state("technical")
                st.session_state.technical_session_id = uuid.uuid4().hex[:10]
                st.session_state.technical_saved_session_id = None
                # Clear previous technical answer input and speech session keys
                for k in list(st.session_state.keys()):
                    if any(k.startswith(prefix) for prefix in [
                        "tech_ans_input_", "voice_dur_", "tech_spoken_",
                        "tech_countdown_done_", "sub_edit_ans_", "text_area_q_"
                    ]):
                        del st.session_state[k]
                if gen_result.source == "gemini":
                    st.toast("AI-generated using Gemini.", icon="✨")
                elif gen_result.source == "openai":
                    st.toast("AI-generated using OpenAI.", icon="🤖")
                elif gen_result.fallback_used:
                    st.toast(
                        gen_result.error_message or "Using built-in questions because AI services are unavailable.",
                        icon="ℹ️",
                    )
                st.session_state.current_page = 'technical_interview'
                scroll_to_top()
                st.rerun()
                return

