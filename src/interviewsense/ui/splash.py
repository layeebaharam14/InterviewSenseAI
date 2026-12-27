"""Branded full-viewport splash / loading screen for InterviewSense AI.

Guarantees exact horizontal and vertical centering by:
1. Disabling ``transform`` / ``animation`` / ``filter`` / ``max-width`` on all
   Streamlit ancestor containers while the splash is mounted (preventing CSS
   containing-block hijacking of ``position: fixed``).
2. Using zero-indentation HTML so CommonMark never wraps inner tags in code blocks.
3. Rendering ``.splash-overlay`` with ``position: fixed; inset: 0; display: grid; place-items: center;``.
"""

from __future__ import annotations

import time

import streamlit as st

SPLASH_DURATION_SECONDS = 2.0


def render_splash_screen(*, duration_seconds: float = SPLASH_DURATION_SECONDS) -> None:
    """Display the centered branded splash screen once, then advance to public landing."""
    placeholder = st.empty()
    with placeholder.container():
        st.markdown(
            """<div id="splash-screen-active" class="splash-overlay" role="status" aria-label="Loading InterviewSense AI">
<style>
/* Prevent any Streamlit ancestor from creating a transform/filter containing block */
html:has(#splash-screen-active),
body:has(#splash-screen-active),
.stApp:has(#splash-screen-active),
[data-testid="stAppViewContainer"]:has(#splash-screen-active),
[data-testid="stMain"]:has(#splash-screen-active),
section.main:has(#splash-screen-active),
.main:has(#splash-screen-active),
.block-container:has(#splash-screen-active),
[data-testid="stMainBlockContainer"]:has(#splash-screen-active),
[data-testid="block-container"]:has(#splash-screen-active),
[data-testid="stVerticalBlock"]:has(#splash-screen-active),
[data-testid="stElementContainer"]:has(#splash-screen-active),
[data-testid="stMarkdown"]:has(#splash-screen-active),
[data-testid="stMarkdownContainer"]:has(#splash-screen-active) {
    animation: none !important;
    transform: none !important;
    filter: none !important;
    backdrop-filter: none !important;
    perspective: none !important;
    contain: none !important;
    overflow: hidden !important;
    padding: 0 !important;
    margin: 0 !important;
    max-width: none !important;
    width: 100vw !important;
    min-height: 100vh !important;
    min-height: 100dvh !important;
}
header[data-testid="stHeader"],
[data-testid="stHeader"],
div[data-testid="stToolbar"],
#bg-video,
#video-overlay {
    display: none !important;
}
.splash-overlay {
    position: fixed !important;
    top: 0 !important;
    right: 0 !important;
    bottom: 0 !important;
    left: 0 !important;
    inset: 0 !important;
    width: 100vw !important;
    height: 100vh !important;
    height: 100dvh !important;
    z-index: 2147483647 !important;
    display: grid !important;
    place-items: center !important;
    margin: 0 !important;
    padding: 1.5rem !important;
    box-sizing: border-box !important;
    overflow: hidden !important;
    background: radial-gradient(circle at 50% 45%, rgba(14, 72, 138, 0.38) 0%, rgba(4, 15, 36, 0.96) 52%, #020617 100%) !important;
    animation: splashFadeOut 0.4s ease-in-out 1.6s forwards !important;
}
.splash-inner {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    width: min(520px, 92vw) !important;
    margin: 0 auto !important;
    padding: 0 !important;
    animation: splashRiseIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}
.splash-orb {
    position: relative !important;
    width: 96px !important;
    height: 96px !important;
    border-radius: 50% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    margin: 0 auto 1.65rem auto !important;
    background: radial-gradient(circle, rgba(56, 189, 248, 0.24) 0%, rgba(0, 114, 255, 0.08) 70%) !important;
    border: 1.5px solid rgba(56, 189, 248, 0.5) !important;
    box-shadow: 0 0 42px rgba(0, 198, 255, 0.36), inset 0 0 26px rgba(56, 189, 248, 0.18) !important;
}
.splash-orb::after {
    content: "" !important;
    position: absolute !important;
    inset: -10px !important;
    border-radius: 50% !important;
    border: 2.2px solid transparent !important;
    border-top-color: #38bdf8 !important;
    border-right-color: rgba(0, 198, 255, 0.55) !important;
    animation: splashSpin 1.15s linear infinite !important;
}
.splash-orb-core {
    width: 26px !important;
    height: 26px !important;
    border-radius: 50% !important;
    background: linear-gradient(135deg, #bae6fd, #0072ff) !important;
    box-shadow: 0 0 22px rgba(56, 189, 248, 0.95) !important;
    animation: splashPulse 1.4s ease-in-out infinite !important;
}
.splash-title {
    font-size: clamp(2.15rem, 4.6vw, 3.15rem) !important;
    font-weight: 800 !important;
    letter-spacing: -0.025em !important;
    line-height: 1.1 !important;
    color: #ffffff !important;
    margin: 0 0 0.55rem 0 !important;
    padding: 0 !important;
    text-align: center !important;
    width: 100% !important;
    text-shadow: 0 0 28px rgba(0, 198, 255, 0.38) !important;
}
.splash-title span {
    color: #38bdf8 !important;
    text-shadow: 0 0 24px rgba(56, 189, 248, 0.7) !important;
}
.splash-sub {
    font-size: 1rem !important;
    font-weight: 400 !important;
    color: #94a3b8 !important;
    letter-spacing: 0.03em !important;
    margin: 0 auto 1.85rem auto !important;
    padding: 0 !important;
    text-align: center !important;
    width: 100% !important;
    max-width: none !important;
}
.splash-bar-track {
    width: min(260px, 72vw) !important;
    height: 4px !important;
    border-radius: 999px !important;
    background: rgba(56, 189, 248, 0.16) !important;
    overflow: hidden !important;
    margin: 0 auto !important;
}
.splash-bar-fill {
    height: 100% !important;
    width: 100% !important;
    border-radius: 999px !important;
    background: linear-gradient(90deg, #0072ff, #38bdf8, #bae6fd) !important;
    box-shadow: 0 0 16px rgba(56, 189, 248, 0.85) !important;
    transform-origin: left center !important;
    animation: splashProgress 1.6s cubic-bezier(0.4, 0, 0.2, 1) forwards !important;
}
@keyframes splashSpin { to { transform: rotate(360deg); } }
@keyframes splashPulse {
    0%, 100% { transform: scale(1); opacity: 0.9; }
    50% { transform: scale(1.16); opacity: 1; }
}
@keyframes splashProgress {
    from { transform: scaleX(0.04); }
    to { transform: scaleX(1); }
}
@keyframes splashRiseIn {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
}
@keyframes splashFadeOut {
    from { opacity: 1; }
    to { opacity: 0; pointer-events: none; }
}
</style>
<div class="splash-inner">
<div class="splash-orb"><div class="splash-orb-core"></div></div>
<h1 class="splash-title">InterviewSense <span>AI</span></h1>
<p class="splash-sub">Real-Time Interview Performance Analyzer</p>
<div class="splash-bar-track"><div class="splash-bar-fill"></div></div>
</div>
</div>""",
            unsafe_allow_html=True,
        )

    if duration_seconds > 0:
        time.sleep(duration_seconds)

    placeholder.empty()
    st.session_state.splash_shown = True
    st.session_state.current_page = "public_landing"
    if "public_tab" not in st.session_state:
        st.session_state.public_tab = "Home"
    st.rerun()
