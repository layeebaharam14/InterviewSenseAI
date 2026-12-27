"""Reusable authenticated Profile Dropdown for InterviewSense AI headers.

Renders a compact pill trigger (avatar icon, user's name, dropdown chevron) in
the upper-right header and opens a glassmorphism dropdown panel containing:
- Profile summary (avatar, full name, email, active status badge)
- Account Information (Full Name, Email Address, Member Since from SQLite)
- Quick Access button to the protected Personal Progress Dashboard
- Explicit Logout action at the bottom with subtle red accent

Uses Streamlit's native ``st.popover`` so clicking outside the panel closes it
cleanly without ending the user's session, and preserves ``auth_logout_button``
for backward compatibility across existing tests.
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import Any, Optional

import streamlit as st

from src.interviewsense.auth import get_current_user, logout_user_session
from src.interviewsense.utils.styling import scroll_to_top

_AVATAR_LARGE_SVG = """<svg width="46" height="46" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><defs><linearGradient id="pmAvatarBg" x1="0" y1="0" x2="48" y2="48" gradientUnits="userSpaceOnUse"><stop stop-color="#38bdf8"/><stop offset="1" stop-color="#2563eb"/></linearGradient><linearGradient id="pmAvatarFg" x1="24" y1="12" x2="24" y2="42" gradientUnits="userSpaceOnUse"><stop stop-color="#e0f2fe"/><stop offset="1" stop-color="#7dd3fc"/></linearGradient></defs><circle cx="24" cy="24" r="23" fill="rgba(14,165,233,0.18)" stroke="#38bdf8" stroke-width="1.6"/><circle cx="24" cy="18.5" r="7.5" fill="url(#pmAvatarFg)"/><path d="M9.5 39.2C12.2 32.5 17.5 29 24 29C30.5 29 35.8 32.5 38.5 39.2C34.7 42.8 29.6 45 24 45C18.4 45 13.3 42.8 9.5 39.2Z" fill="url(#pmAvatarBg)"/></svg>"""

_ROW_ICONS = {
    "user": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"></circle><path d="M4 20c0-4 3.6-7 8-7s8 3 8 7"></path></svg>""",
    "mail": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"></rect><path d="M3 7l9 6 9-6"></path></svg>""",
    "calendar": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"></rect><path d="M3.5 9.5h17M8 3v4M16 3v4"></path></svg>""",
}


def format_member_since(raw_value: Optional[str]) -> str:
    """Format a SQLite timestamp string as ``Mon DD, YYYY`` without inventing dates."""
    if not raw_value:
        return "Unavailable"
    text = str(raw_value).strip()
    if not text:
        return "Unavailable"
    for fmt in (
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(text, fmt).strftime("%b %d, %Y")
        except ValueError:
            continue
    try:
        iso_norm = text.replace("Z", "+00:00")
        return datetime.fromisoformat(iso_norm).strftime("%b %d, %Y")
    except ValueError:
        return text


def _inject_profile_menu_css() -> None:
    raw_css = """
div[data-testid="stElementContainer"]:has(#profile-menu-css-marker) {
    display: none !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
.st-key-profile_dropdown_popover {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-end !important;
    margin: 0 !important;
    padding: 0 !important;
    width: auto !important;
    line-height: 1 !important;
}
.st-key-profile_dropdown_popover > div,
.st-key-profile_dropdown_popover [data-testid="stPopover"] {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-end !important;
    margin: 0 !important;
    padding: 0 !important;
    width: auto !important;
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"] {
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 0.42rem !important;
    height: 38px !important;
    min-height: 38px !important;
    width: auto !important;
    max-width: 240px !important;
    padding: 0 0.85rem 0 0.7rem !important;
    margin: 0 !important;
    border-radius: 999px !important;
    background: linear-gradient(135deg, rgba(10, 30, 68, 0.86) 0%, rgba(5, 18, 44, 0.92) 100%) !important;
    border: 1.5px solid rgba(56, 189, 248, 0.58) !important;
    color: #f8fafc !important;
    font-size: 0.88rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.01em !important;
    box-shadow: 0 0 16px rgba(34, 211, 238, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.18) !important;
    white-space: nowrap !important;
    transition: border-color 0.22s ease, box-shadow 0.22s ease, background 0.22s ease, transform 0.2s ease !important;
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"]:hover,
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"][aria-expanded="true"] {
    border-color: #22d3ee !important;
    background: linear-gradient(135deg, rgba(14, 48, 98, 0.92) 0%, rgba(8, 28, 62, 0.95) 100%) !important;
    box-shadow: 0 0 22px rgba(34, 211, 238, 0.36), inset 0 1px 0 rgba(186, 230, 253, 0.28) !important;
    color: #ffffff !important;
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"] p {
    margin: 0 !important;
    padding: 0 !important;
    font-size: 0.88rem !important;
    font-weight: 700 !important;
    color: #f8fafc !important;
    max-width: 145px !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
    line-height: 1.2 !important;
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"] [data-testid="stIconMaterial"] {
    color: #38bdf8 !important;
    font-size: 1.22rem !important;
    filter: drop-shadow(0 0 6px rgba(56, 189, 248, 0.45));
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"] svg {
    color: #7dd3fc !important;
    stroke: #7dd3fc !important;
    width: 16px !important;
    height: 16px !important;
    flex-shrink: 0 !important;
    transition: transform 0.2s ease !important;
}
.st-key-profile_dropdown_popover button[data-testid="stPopoverButton"][aria-expanded="true"] svg {
    transform: rotate(180deg) !important;
}
div[data-baseweb="popover"]:has(.pm-card-root),
div[data-testid="stPopoverBody"]:has(.pm-card-root) {
    background: linear-gradient(155deg, rgba(8, 22, 54, 0.96) 0%, rgba(3, 12, 32, 0.98) 100%) !important;
    backdrop-filter: blur(22px) !important;
    -webkit-backdrop-filter: blur(22px) !important;
    border: 1px solid rgba(56, 189, 248, 0.56) !important;
    border-radius: 18px !important;
    box-shadow: 0 22px 54px rgba(0, 0, 0, 0.68), 0 0 32px rgba(34, 211, 238, 0.2), inset 0 1px 0 rgba(186, 230, 253, 0.2) !important;
    padding: 1.15rem 1.2rem 0.95rem 1.2rem !important;
    width: 332px !important;
    max-width: calc(100vw - 24px) !important;
    box-sizing: border-box !important;
    z-index: 1000050 !important;
    overflow: hidden !important;
    animation: pmFadeSlide 0.18s ease-out !important;
}
div[data-baseweb="popover"]:has(.pm-card-root) > div {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) [data-testid="stVerticalBlock"] {
    gap: 0.55rem !important;
    padding: 0 !important;
    margin: 0 !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) [data-testid="stElementContainer"],
div[data-testid="stPopoverBody"]:has(.pm-card-root) .stMarkdown,
div[data-testid="stPopoverBody"]:has(.pm-card-root) [data-testid="stMarkdownContainer"] {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
}
@keyframes pmFadeSlide {
    from { opacity: 0; transform: translateY(-6px) scale(0.985); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}
.pm-card-root {
    width: 100%;
    text-align: left;
    color: #f8fafc;
}
.pm-top-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.7rem;
    padding-bottom: 0.85rem;
    border-bottom: 1px solid rgba(56, 189, 248, 0.24);
}
.pm-identity {
    display: flex;
    align-items: center;
    gap: 0.72rem;
    min-width: 0;
    flex: 1 1 auto;
}
.pm-avatar-wrap {
    width: 46px;
    height: 46px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.36));
}
.pm-id-text {
    min-width: 0;
    flex: 1 1 auto;
}
.pm-name {
    color: #ffffff;
    font-size: 1.04rem;
    font-weight: 800;
    line-height: 1.2;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
.pm-email {
    color: #cbd5e1;
    font-size: 0.78rem;
    line-height: 1.3;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    margin-top: 0.14rem;
}
.pm-active-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    padding: 0.2rem 0.62rem;
    border-radius: 999px;
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(52, 211, 153, 0.55);
    color: #6ee7b7;
    font-size: 0.72rem;
    font-weight: 700;
    white-space: nowrap;
    flex-shrink: 0;
}
.pm-active-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 8px rgba(52, 211, 153, 0.85);
}
.pm-section-title {
    color: #f8fafc;
    font-size: 0.84rem;
    font-weight: 700;
    letter-spacing: 0.015em;
    margin: 0.78rem 0 0.3rem 0;
}
.pm-info-list {
    display: flex;
    flex-direction: column;
    margin: 0 0 0.3rem 0;
}
.pm-info-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.7rem;
    padding: 0.52rem 0;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}
.pm-info-row:last-child {
    border-bottom: none;
}
.pm-info-label {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: #cbd5e1;
    font-size: 0.8rem;
    font-weight: 500;
    white-space: nowrap;
    flex-shrink: 0;
}
.pm-info-val {
    color: #f1f5f9;
    font-size: 0.8rem;
    font-weight: 600;
    text-align: right;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    min-width: 0;
}
.st-key-profile_menu_dashboard_btn {
    width: 100% !important;
    margin: 0.18rem 0 0.1rem 0 !important;
}
.st-key-profile_menu_dashboard_btn button {
    width: 100% !important;
    height: 42px !important;
    min-height: 42px !important;
    border-radius: 11px !important;
    background: linear-gradient(110deg, rgba(14, 116, 144, 0.34) 0%, rgba(30, 64, 175, 0.32) 100%) !important;
    border: 1.5px solid rgba(34, 211, 238, 0.65) !important;
    color: #ffffff !important;
    font-size: 0.86rem !important;
    font-weight: 700 !important;
    box-shadow: 0 0 18px rgba(34, 211, 238, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.2) !important;
    transition: all 0.22s ease !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 0.42rem !important;
    padding: 0 0.9rem !important;
}
.st-key-profile_menu_dashboard_btn button:hover {
    background: linear-gradient(110deg, rgba(6, 182, 212, 0.44) 0%, rgba(37, 99, 235, 0.44) 100%) !important;
    border-color: #67e8f9 !important;
    box-shadow: 0 0 24px rgba(34, 211, 238, 0.34) !important;
    transform: translateY(-1px) !important;
}
.st-key-profile_menu_dashboard_btn button p {
    color: #ffffff !important;
    font-size: 0.86rem !important;
    font-weight: 700 !important;
    margin: 0 !important;
}
.st-key-profile_menu_dashboard_btn button [data-testid="stIconMaterial"] {
    color: #22d3ee !important;
    font-size: 1.12rem !important;
}
.pm-logout-divider {
    width: 100%;
    height: 1px;
    background: rgba(148, 163, 184, 0.2);
    margin: 0.22rem 0 0.1rem 0;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button {
    width: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    display: block !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button {
    width: 100% !important;
    height: 38px !important;
    min-height: 38px !important;
    border-radius: 10px !important;
    background: transparent !important;
    border: 1px solid transparent !important;
    color: #f87171 !important;
    font-size: 0.86rem !important;
    font-weight: 700 !important;
    box-shadow: none !important;
    justify-content: flex-start !important;
    padding: 0 0.55rem !important;
    transition: all 0.2s ease !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button:hover {
    background: rgba(239, 68, 68, 0.15) !important;
    border-color: rgba(248, 113, 113, 0.45) !important;
    color: #fca5a5 !important;
    box-shadow: 0 0 14px rgba(239, 68, 68, 0.18) !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button p {
    color: #f87171 !important;
    font-size: 0.86rem !important;
    font-weight: 700 !important;
    margin: 0 !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button:hover p {
    color: #fca5a5 !important;
}
div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button [data-testid="stIconMaterial"] {
    color: #f87171 !important;
    font-size: 1.1rem !important;
}
@media (max-width: 640px) {
    .st-key-profile_dropdown_popover button[data-testid="stPopoverButton"] p {
        max-width: 90px !important;
    }
    div[data-baseweb="popover"]:has(.pm-card-root),
    div[data-testid="stPopoverBody"]:has(.pm-card-root) {
        width: calc(100vw - 24px) !important;
    }
}
@media (prefers-reduced-motion: reduce) {
    div[data-baseweb="popover"]:has(.pm-card-root),
    div[data-testid="stPopoverBody"]:has(.pm-card-root) {
        animation: none !important;
    }
    .st-key-profile_dropdown_popover button[data-testid="stPopoverButton"],
    .st-key-profile_menu_dashboard_btn button,
    div[data-testid="stPopoverBody"]:has(.pm-card-root) .st-key-auth_logout_button button {
        transition: none !important;
        transform: none !important;
    }
}
"""
    compact_css = "\n".join(line.strip() for line in raw_css.splitlines() if line.strip())
    st.markdown(
        f'<style>\n{compact_css}\n</style>\n<div id="profile-menu-css-marker"></div>',
        unsafe_allow_html=True,
    )


def render_profile_dropdown(user: Optional[dict[str, Any]] = None) -> None:
    """Render the authenticated upper-right profile pill and dropdown panel."""
    active_user = user if user is not None else get_current_user()
    if not isinstance(active_user, dict):
        return

    raw_name = str(active_user.get("name") or active_user.get("email") or "User").strip() or "User"
    raw_email = str(active_user.get("email") or "Unavailable").strip() or "Unavailable"
    member_since = format_member_since(active_user.get("created_at"))

    safe_name = html.escape(raw_name)
    safe_email = html.escape(raw_email)
    safe_member_since = html.escape(member_since)

    # Short trigger label keeps header compact; full name appears inside the dropdown.
    trigger_label = raw_name if len(raw_name) <= 22 else f"{raw_name[:20].rstrip()}…"

    _inject_profile_menu_css()

    with st.popover(
        trigger_label,
        icon=":material/account_circle:",
        key="profile_dropdown_popover",
    ):
        st.markdown(
            f"""<div class="pm-card-root">
<div class="pm-top-row">
<div class="pm-identity">
<div class="pm-avatar-wrap">{_AVATAR_LARGE_SVG}</div>
<div class="pm-id-text">
<div class="pm-name" title="{safe_name}">{safe_name}</div>
<div class="pm-email" title="{safe_email}">{safe_email}</div>
</div>
</div>
<span class="pm-active-badge"><span class="pm-active-dot"></span>Active</span>
</div>
<div class="pm-section-title">Account Information</div>
<div class="pm-info-list">
<div class="pm-info-row"><span class="pm-info-label">{_ROW_ICONS["user"]}Full Name</span><span class="pm-info-val" title="{safe_name}">{safe_name}</span></div>
<div class="pm-info-row"><span class="pm-info-label">{_ROW_ICONS["mail"]}Email Address</span><span class="pm-info-val" title="{safe_email}">{safe_email}</span></div>
<div class="pm-info-row"><span class="pm-info-label">{_ROW_ICONS["calendar"]}Member Since</span><span class="pm-info-val">{safe_member_since}</span></div>
</div>
</div>""",
            unsafe_allow_html=True,
        )

        if st.button(
            "Personal Progress Dashboard →",
            key="profile_menu_dashboard_btn",
            icon=":material/bar_chart:",
            type="secondary",
            width="stretch",
        ):
            st.session_state.current_page = "progress_dashboard"
            scroll_to_top()
            st.rerun()

        st.markdown('<div class="pm-logout-divider"></div>', unsafe_allow_html=True)

        if st.button(
            "Logout",
            key="auth_logout_button",
            icon=":material/logout:",
            type="secondary",
            width="stretch",
        ):
            logout_user_session()
            scroll_to_top()
            st.rerun()
