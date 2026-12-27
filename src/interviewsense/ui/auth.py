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
    """Apply consistent glassmorphic styling scoped to authentication pages."""
    st.markdown(
        """<style>
div[data-testid="stElementContainer"]:has(#auth-style-marker) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-auth_card {
    max-width: 460px !important;
    margin: 2.2rem auto 2rem auto !important;
    padding: 2rem 2.2rem 1.8rem 2.2rem !important;
    background: linear-gradient(145deg, rgba(11, 17, 32, 0.88), rgba(15, 23, 42, 0.92)) !important;
    border: 1px solid rgba(56, 189, 248, 0.28) !important;
    border-radius: 18px !important;
    box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45), 0 0 28px rgba(0, 234, 255, 0.08) !important;
    backdrop-filter: blur(14px) !important;
}
.auth-brand {
    text-align: center;
    margin-bottom: 1.1rem;
}
.auth-brand-title {
    font-size: 1.85rem;
    font-weight: 800;
    color: #ffffff;
    text-shadow: 0 0 20px rgba(0, 234, 255, 0.45);
    margin: 0 0 0.25rem 0;
}
.auth-brand-subtitle {
    font-size: 0.95rem;
    color: #94a3b8;
    margin: 0;
}
.auth-divider {
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(56, 189, 248, 0.35), transparent);
    margin: 1rem 0 1rem 0;
}
.auth-footer-note {
    text-align: center;
    color: #94a3b8;
    font-size: 0.88rem;
    margin: 0.4rem 0 0.5rem 0;
}
.auth-pw-hint {
    color: #94a3b8;
    font-size: 0.78rem;
    margin-top: -0.35rem;
    margin-bottom: 0.65rem;
}
.st-key-auth_card [data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
}
.st-key-auth_card input {
    background-color: rgba(2, 6, 23, 0.75) !important;
    color: #f8fafc !important;
    border: 1px solid rgba(56, 189, 248, 0.25) !important;
    border-radius: 10px !important;
}
.st-key-auth_card input:focus {
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 1px #38bdf8 !important;
}
.st-key-auth_card label {
    color: #e2e8f0 !important;
    font-weight: 600 !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"],
.st-key-auth_card button[kind="primary"] {
    background: linear-gradient(90deg, #00c6ff, #0072ff) !important;
    border: none !important;
    border-radius: 12px !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    box-shadow: 0 0 20px rgba(0, 198, 255, 0.35) !important;
}
.st-key-auth_card button[kind="primaryFormSubmit"]:hover,
.st-key-auth_card button[kind="primary"]:hover {
    box-shadow: 0 0 28px rgba(0, 198, 255, 0.55) !important;
}
.st-key-auth_card button[kind="secondary"] {
    background: rgba(15, 23, 42, 0.75) !important;
    border: 1px solid rgba(56, 189, 248, 0.35) !important;
    border-radius: 10px !important;
    color: #38bdf8 !important;
    font-weight: 600 !important;
}
</style><div id="auth-style-marker"></div>""",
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
