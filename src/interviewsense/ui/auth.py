"""Login, Registration, and Account Bar UI for InterviewSense AI.

Styled to match the existing dark-navy glassmorphic theme with cyan neon
accents used across the landing and interview pages.
"""

from __future__ import annotations

import html

import streamlit as st

from src.interviewsense.auth import (
    authenticate_user,
    get_current_user,
    login_user_session,
    logout_user_session,
    register_user,
)
from src.interviewsense.utils.styling import scroll_to_top


def _inject_auth_css() -> None:
    """Apply cohesive dark glassmorphic card & bright light-input styling scoped to auth pages."""
    raw_css = """
div[data-testid="stElementContainer"]:has(#auth-style-marker) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-auth_card {
    max-width: 456px !important;
    width: 100% !important;
    margin: 1.8rem auto 1.8rem auto !important;
    padding: 1.95rem 2.1rem 1.7rem 2.1rem !important;
    background: linear-gradient(155deg, rgba(8, 22, 52, 0.88) 0%, rgba(4, 14, 34, 0.92) 100%) !important;
    border: 1px solid rgba(56, 189, 248, 0.34) !important;
    border-radius: 20px !important;
    box-shadow: 0 24px 56px rgba(0, 0, 0, 0.52), 0 0 32px rgba(6, 182, 212, 0.12), inset 0 1px 0 rgba(186, 230, 253, 0.14) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    box-sizing: border-box !important;
}
.auth-brand {
    text-align: center;
    margin-bottom: 0.95rem;
}
.auth-brand-title {
    font-size: 1.8rem !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em !important;
    color: #ffffff !important;
    text-shadow: 0 0 22px rgba(34, 211, 238, 0.42) !important;
    margin: 0 0 0.28rem 0 !important;
    line-height: 1.2 !important;
}
.auth-brand-subtitle {
    font-size: 0.93rem !important;
    color: #cbd5e1 !important;
    margin: 0 !important;
    line-height: 1.45 !important;
}
.auth-divider {
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(56, 189, 248, 0.36), transparent);
    margin: 0.95rem 0 0.95rem 0;
}
.auth-footer-note {
    text-align: center !important;
    color: #cbd5e1 !important;
    font-size: 0.88rem !important;
    margin: 0.25rem 0 0.55rem 0 !important;
}
.auth-pw-hint {
    color: #94a3b8 !important;
    font-size: 0.77rem !important;
    line-height: 1.38 !important;
    margin: -0.25rem 0 0.65rem 0 !important;
}
.st-key-auth_card [data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    margin: 0 !important;
    background: transparent !important;
    box-shadow: none !important;
}
.st-key-auth_card [data-testid="stTextInput"] {
    margin-bottom: 0.55rem !important;
}
.st-key-auth_card [data-testid="stWidgetLabel"] label,
.st-key-auth_card [data-testid="stWidgetLabel"] p,
.st-key-auth_card label {
    color: #e2e8f0 !important;
    font-size: 0.89rem !important;
    font-weight: 600 !important;
    margin-bottom: 0.32rem !important;
    letter-spacing: 0.01em !important;
    text-shadow: none !important;
}
/* Unified white/off-white input shell (covers both text & password toggle seamlessly) */
.st-key-auth_card [data-baseweb="input"],
.st-key-auth_card [data-testid="stTextInputRootElement"] {
    background-color: #F4F6FA !important;
    border: 1.5px solid #CBD5E1 !important;
    border-radius: 10px !important;
    min-height: 46px !important;
    height: 46px !important;
    box-shadow: 0 2px 6px rgba(2, 6, 23, 0.22) !important;
    overflow: hidden !important;
    display: flex !important;
    align-items: center !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background-color 0.2s ease !important;
}
.st-key-auth_card [data-baseweb="input"]:hover,
.st-key-auth_card [data-testid="stTextInputRootElement"]:hover {
    background-color: #FFFFFF !important;
    border-color: #93C5FD !important;
}
.st-key-auth_card [data-baseweb="input"]:focus-within,
.st-key-auth_card [data-testid="stTextInputRootElement"]:focus-within {
    background-color: #FFFFFF !important;
    border-color: #06B6D4 !important;
    box-shadow: 0 0 0 3px rgba(6, 182, 212, 0.28), 0 0 14px rgba(34, 211, 238, 0.24) !important;
}
.st-key-auth_card [data-baseweb="base-input"] {
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    height: 100% !important;
    flex: 1 1 auto !important;
}
.st-key-auth_card input {
    background-color: transparent !important;
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
    caret-color: #0284C7 !important;
    border: none !important;
    outline: none !important;
    box-shadow: none !important;
    border-radius: 0 !important;
    font-size: 0.95rem !important;
    font-weight: 500 !important;
    padding: 0.65rem 0.95rem !important;
    height: 100% !important;
    line-height: 1.4 !important;
}
.st-key-auth_card input::placeholder {
    color: #6B7280 !important;
    -webkit-text-fill-color: #6B7280 !important;
    opacity: 1 !important;
    font-weight: 400 !important;
}
.st-key-auth_card input:-webkit-autofill,
.st-key-auth_card input:-webkit-autofill:hover,
.st-key-auth_card input:-webkit-autofill:focus {
    -webkit-box-shadow: 0 0 0 1000px #FFFFFF inset !important;
    -webkit-text-fill-color: #111827 !important;
    transition: background-color 5000s ease-in-out 0s !important;
}
/* Seamless password show/hide toggle inside the white field */
.st-key-auth_card [data-baseweb="input"] > div:last-child,
.st-key-auth_card [data-testid="textInputRootElement"] button,
.st-key-auth_card [data-testid="stTextInputRootElement"] button,
.st-key-auth_card [data-baseweb="input"] button {
    background-color: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    color: #475569 !important;
    min-height: 100% !important;
    height: 44px !important;
    width: 42px !important;
    min-width: 42px !important;
    padding: 0 !important;
    margin: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    cursor: pointer !important;
    transform: none !important;
    transition: color 0.18s ease, background-color 0.18s ease !important;
}
.st-key-auth_card [data-baseweb="input"] button svg,
.st-key-auth_card [data-testid="stTextInputRootElement"] button svg,
.st-key-auth_card [data-testid="stTextInputRootElement"] button [data-testid="stIconMaterial"] {
    fill: #475569 !important;
    color: #475569 !important;
    font-size: 19px !important;
    width: 19px !important;
    height: 19px !important;
    line-height: 19px !important;
    transition: fill 0.18s ease, color 0.18s ease !important;
}
.st-key-auth_card [data-baseweb="input"] button:hover,
.st-key-auth_card [data-testid="stTextInputRootElement"] button:hover {
    background-color: rgba(14, 165, 233, 0.12) !important;
    box-shadow: none !important;
    transform: none !important;
}
.st-key-auth_card [data-baseweb="input"] button:hover svg,
.st-key-auth_card [data-testid="stTextInputRootElement"] button:hover svg,
.st-key-auth_card [data-testid="stTextInputRootElement"] button:hover [data-testid="stIconMaterial"] {
    fill: #0284C7 !important;
    color: #0284C7 !important;
}
/* Primary Form Submit / Action Buttons (Log In & Register) */
.st-key-auth_card [data-testid="stFormSubmitButton"] {
    margin-top: 0.65rem !important;
    width: 100% !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"],
.st-key-auth_card button[kind="primary"],
.st-key-auth_card button[data-testid="stBaseButton-primaryFormSubmit"],
.st-key-auth_card button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(110deg, #2563EB 0%, #06B6D4 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    min-height: 48px !important;
    height: 48px !important;
    width: 100% !important;
    max-width: none !important;
    padding: 0 1.4rem !important;
    font-size: 0.98rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.03em !important;
    text-transform: none !important;
    box-shadow: 0 8px 24px rgba(6, 182, 212, 0.34), 0 2px 6px rgba(37, 99, 235, 0.25) !important;
    transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"] p,
.st-key-auth_card button[kind="primary"] p,
.st-key-auth_card button[data-testid="stBaseButton-primaryFormSubmit"] p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
    font-size: 0.98rem !important;
    margin: 0 !important;
    text-shadow: none !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"]:hover,
.st-key-auth_card button[kind="primary"]:hover,
.st-key-auth_card button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    filter: brightness(1.08) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 12px 30px rgba(6, 182, 212, 0.5), 0 0 18px rgba(34, 211, 238, 0.28) !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"]:active,
.st-key-auth_card button[kind="primary"]:active,
.st-key-auth_card button[data-testid="stBaseButton-primaryFormSubmit"]:active {
    transform: translateY(0) scale(0.99) !important;
    filter: brightness(0.97) !important;
    box-shadow: 0 4px 14px rgba(6, 182, 212, 0.32) !important;
}
/* Secondary Outlined Buttons (Create an Account, Back to Login, Back to Home) */
.st-key-auth_card .stButton {
    margin: 0.22rem 0 !important;
    width: 100% !important;
}
.st-key-auth_card button[kind="secondary"],
.st-key-auth_card button[data-testid="stBaseButton-secondary"] {
    background: rgba(8, 22, 52, 0.55) !important;
    border: 1px solid rgba(56, 189, 248, 0.42) !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
    min-height: 44px !important;
    height: 44px !important;
    width: 100% !important;
    max-width: none !important;
    padding: 0 1.2rem !important;
    font-size: 0.92rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    text-transform: none !important;
    box-shadow: none !important;
    transition: transform 0.2s ease, border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease !important;
}
.st-key-auth_card button[kind="secondary"] p,
.st-key-auth_card button[data-testid="stBaseButton-secondary"] p {
    color: #F8FAFC !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    margin: 0 !important;
    text-shadow: none !important;
}
.st-key-auth_card button[kind="secondary"]:hover,
.st-key-auth_card button[data-testid="stBaseButton-secondary"]:hover {
    background: rgba(14, 116, 144, 0.22) !important;
    border-color: #22D3EE !important;
    color: #FFFFFF !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 20px rgba(6, 182, 212, 0.22) !important;
}
.st-key-auth_card button[kind="secondary"]:active,
.st-key-auth_card button[data-testid="stBaseButton-secondary"]:active {
    transform: translateY(0) !important;
}
@media (max-width: 540px) {
    .st-key-auth_card {
        margin: 1rem auto !important;
        padding: 1.45rem 1.25rem 1.35rem 1.25rem !important;
        border-radius: 16px !important;
    }
}
@media (prefers-reduced-motion: reduce) {
    .st-key-auth_card button,
    .st-key-auth_card [data-baseweb="input"] {
        transition: none !important;
        transform: none !important;
    }
}
"""
    compact_css = "\n".join(line.strip() for line in raw_css.splitlines() if line.strip())
    st.markdown(
        f"<style>\n{compact_css}\n</style>\n<div id=\"auth-style-marker\"></div>",
        unsafe_allow_html=True,
    )


def render_login_page() -> None:
    """Render the InterviewSense AI login page."""
    _inject_auth_css()

    with st.container(key="auth_card"):
        st.markdown(
            """
            <div class="auth-brand">
                <p class="auth-brand-title">🎯 InterviewSense AI</p>
                <p class="auth-brand-subtitle">Sign in to continue to your interview studio</p>
            </div>
            <div class="auth-divider"></div>
            """,
            unsafe_allow_html=True,
        )

        flash = st.session_state.get("auth_flash_success")
        if flash:
            st.success(flash)
            st.session_state.auth_flash_success = None

        error_box = st.empty()

        with st.form("login_form", clear_on_submit=True):
            email = st.text_input(
                "Email address",
                value=st.session_state.get("_login_email_draft", ""),
                placeholder="you@example.com",
                key="login_email_input",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login_password_input",
            )
            submitted = st.form_submit_button(
                "Log In",
                type="primary",
                width="stretch",
            )

        if submitted:
            st.session_state["_login_email_draft"] = email
            with st.spinner("Signing in..."):
                result = authenticate_user(email, password)
            if result.success and result.user is not None:
                st.session_state["_login_email_draft"] = ""
                st.session_state.splash_shown = True
                login_user_session(result.user)
                st.session_state.current_page = "landing"
                st.session_state.current_tab = "Home"
                scroll_to_top()
                st.rerun()
                return
            error_box.error(result.message)

        st.markdown(
            '<div class="auth-divider"></div><p class="auth-footer-note">New to InterviewSense AI?</p>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Create an Account",
            key="goto_register_button",
            type="secondary",
            width="stretch",
        ):
            st.session_state.auth_flash_success = None
            st.session_state.current_page = "register"
            scroll_to_top()
            st.rerun()

        if st.button(
            "← Back to Home",
            key="login_back_to_public",
            type="secondary",
            width="stretch",
        ):
            st.session_state.splash_shown = True
            st.session_state.public_tab = "Home"
            st.session_state.current_page = "public_landing"
            scroll_to_top()
            st.rerun()


def render_register_page() -> None:
    """Render the InterviewSense AI user registration page."""
    _inject_auth_css()

    with st.container(key="auth_card"):
        st.markdown(
            """
            <div class="auth-brand">
                <p class="auth-brand-title">🎯 Create Account</p>
                <p class="auth-brand-subtitle">Join InterviewSense AI to start practicing</p>
            </div>
            <div class="auth-divider"></div>
            """,
            unsafe_allow_html=True,
        )

        feedback_box = st.empty()

        with st.form("register_form", clear_on_submit=True):
            full_name = st.text_input(
                "Full name",
                value=st.session_state.get("_register_name_draft", ""),
                placeholder="Jane Doe",
                key="register_name_input",
            )
            email = st.text_input(
                "Email address",
                value=st.session_state.get("_register_email_draft", ""),
                placeholder="you@example.com",
                key="register_email_input",
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Minimum 8 characters",
                key="register_password_input",
            )
            st.markdown(
                '<div class="auth-pw-hint">Use at least 8 characters with at least one letter and one number.</div>',
                unsafe_allow_html=True,
            )
            confirm_password = st.text_input(
                "Confirm password",
                type="password",
                placeholder="Re-enter your password",
                key="register_confirm_password_input",
            )
            submitted = st.form_submit_button(
                "Register",
                type="primary",
                width="stretch",
            )

        if submitted:
            st.session_state["_register_name_draft"] = full_name
            st.session_state["_register_email_draft"] = email
            with st.spinner("Creating your account..."):
                result = register_user(full_name, email, password, confirm_password)
            if result.success and result.user is not None:
                st.session_state["_register_name_draft"] = ""
                st.session_state["_register_email_draft"] = ""
                st.session_state["_login_email_draft"] = ""
                st.session_state.auth_flash_success = None
                st.session_state.splash_shown = True
                login_user_session(result.user)
                st.session_state.current_page = "landing"
                st.session_state.current_tab = "Home"
                scroll_to_top()
                st.rerun()
                return
            feedback_box.error(result.message)

        st.markdown(
            '<div class="auth-divider"></div><p class="auth-footer-note">Already have an account?</p>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Back to Login",
            key="goto_login_button",
            type="secondary",
            width="stretch",
        ):
            st.session_state.current_page = "login"
            scroll_to_top()
            st.rerun()

        if st.button(
            "← Back to Home",
            key="register_back_to_public",
            type="secondary",
            width="stretch",
        ):
            st.session_state.splash_shown = True
            st.session_state.public_tab = "Home"
            st.session_state.current_page = "public_landing"
            scroll_to_top()
            st.rerun()


def render_account_bar() -> None:
    """Render a compact floating account badge and Logout button when signed in."""
    user = get_current_user()
    if user is None:
        return

    display_name = html.escape(str(user.get("name") or user.get("email") or "User"))

    st.markdown(
        """<style>
div[data-testid="stElementContainer"]:has(#account-bar-style-marker) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-auth_account_bar {
    position: fixed !important;
    top: 0.65rem !important;
    right: 1.15rem !important;
    z-index: 1000002 !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 0.5rem !important;
    background: rgba(11, 17, 32, 0.88) !important;
    border: 1px solid rgba(56, 189, 248, 0.35) !important;
    border-radius: 999px !important;
    padding: 0.22rem 0.45rem 0.22rem 0.8rem !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.38) !important;
    backdrop-filter: blur(12px) !important;
    width: auto !important;
    max-width: 340px !important;
}
.st-key-auth_account_bar > div[data-testid="stVerticalBlock"],
.st-key-auth_account_bar > div[data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    align-items: center !important;
    gap: 0.5rem !important;
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin: 0 !important;
    box-shadow: none !important;
}
.st-key-auth_account_bar [data-testid="stElementContainer"] {
    margin: 0 !important;
    padding: 0 !important;
    width: auto !important;
}
.auth-account-name {
    color: #e2e8f0 !important;
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    max-width: 170px !important;
    margin: 0 !important;
    line-height: 1.2 !important;
}
.st-key-auth_account_bar button {
    background: rgba(239, 68, 68, 0.14) !important;
    border: 1px solid rgba(248, 113, 113, 0.45) !important;
    color: #fca5a5 !important;
    border-radius: 999px !important;
    padding: 0.18rem 0.7rem !important;
    min-height: 1.7rem !important;
    height: 1.7rem !important;
    font-size: 0.76rem !important;
    font-weight: 600 !important;
    line-height: 1 !important;
}
.st-key-auth_account_bar button:hover {
    background: rgba(239, 68, 68, 0.28) !important;
    color: #ffffff !important;
    border-color: rgba(248, 113, 113, 0.8) !important;
}
</style><div id="account-bar-style-marker"></div>""",
        unsafe_allow_html=True,
    )

    with st.container(key="auth_account_bar"):
        st.markdown(
            f'<span class="auth-account-name" title="{display_name}">👤 {display_name}</span>',
            unsafe_allow_html=True,
        )
        if st.button("Logout", key="auth_logout_button", type="secondary"):
            logout_user_session()
            scroll_to_top()
            st.rerun()
