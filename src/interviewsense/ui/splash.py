"""One-time branded introduction shown before the public landing page."""

from __future__ import annotations

import base64
import time
from pathlib import Path

import streamlit as st

from src.interviewsense.ui.public_landing import _BRAND_LOGO_SVG

SPLASH_DURATION_SECONDS = 2.0


@st.cache_data(show_spinner=False)
def _load_robot_artwork() -> str:
    project_root = Path(__file__).resolve().parents[3]
    artwork = project_root / "assets" / "hero_robot.png"
    encoded = base64.b64encode(artwork.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def render_splash_screen() -> None:
    """Show the branded splash once, then continue to the public landing page."""
    robot_artwork = _load_robot_artwork()
    brand_logo = _BRAND_LOGO_SVG.replace(
        "<svg ", '<svg class="splash-brand-logo" ', 1
    )
    laptop_logo = _BRAND_LOGO_SVG.replace(
        "<svg ", '<svg class="splash-laptop-mark" ', 1
    )
    st.markdown(
        f"""
<style>
html:has(#is-splash-root),
body:has(#is-splash-root) {{
    overflow: hidden !important;
}}
body:has(#is-splash-root) #bg-video,
body:has(#is-splash-root) #video-overlay {{
    display: none !important;
}}
div[data-testid="stElementContainer"]:has(#is-splash-root) {{
    position: static !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
}}
.main .block-container:has(#is-splash-root),
[data-testid="stMainBlockContainer"]:has(#is-splash-root) {{
    animation: none !important;
    transform: none !important;
}}
#is-splash-root,
#is-splash-root * {{
    box-sizing: border-box;
}}
#is-splash-root {{
    position: fixed !important;
    inset: 0 !important;
    z-index: 2147483647;
    width: 100vw !important;
    height: 100vh !important;
    height: 100dvh !important;
    overflow: hidden;
    isolation: isolate;
    color: #f8fafc;
    background:
        radial-gradient(ellipse at 50% 48%, rgba(7, 47, 94, 0.42) 0%, rgba(2, 12, 34, 0) 47%),
        radial-gradient(ellipse at 10% 18%, rgba(14, 116, 204, 0.13) 0%, transparent 32%),
        linear-gradient(180deg, #02091e 0%, #03112b 55%, #02091e 100%);
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    animation: splash-entrance 0.42s ease-out both, splash-exit 0.26s ease-in 1.72s forwards;
}}
#is-splash-root::before {{
    content: "";
    position: absolute;
    inset: 0;
    z-index: -1;
    pointer-events: none;
    opacity: 0.62;
    background:
        radial-gradient(circle at 13% 29%, rgba(56, 189, 248, 0.9) 0 1px, transparent 2px),
        radial-gradient(circle at 84% 33%, rgba(56, 189, 248, 0.75) 0 1px, transparent 2px),
        radial-gradient(circle at 93% 55%, rgba(96, 165, 250, 0.7) 0 1px, transparent 2px),
        radial-gradient(circle at 28% 62%, rgba(56, 189, 248, 0.62) 0 1px, transparent 2px),
        radial-gradient(circle at 72% 72%, rgba(96, 165, 250, 0.55) 0 1px, transparent 2px);
}}
.splash-edge {{
    position: absolute;
    z-index: -1;
    pointer-events: none;
}}
.splash-edge-top {{
    top: 0;
    left: 0;
    width: min(35vw, 470px);
    height: min(23vh, 175px);
    opacity: 0.72;
}}
.splash-edge-bottom {{
    right: 0;
    bottom: 0;
    left: 0;
    width: 100%;
    height: clamp(90px, 21vh, 170px);
    opacity: 0.75;
}}
.splash-stage {{
    position: relative;
    width: min(100%, 1040px);
    height: 100%;
    margin: 0 auto;
    padding: max(18px, env(safe-area-inset-top)) clamp(16px, 3vw, 34px) max(24px, env(safe-area-inset-bottom));
    display: grid;
    grid-template-rows: auto minmax(0, 1fr) auto;
    justify-items: center;
}}
.splash-brand {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: clamp(10px, 1.4vw, 18px);
    min-height: clamp(48px, 8vh, 66px);
    white-space: nowrap;
    filter: drop-shadow(0 0 16px rgba(34, 211, 238, 0.14));
}}
.splash-brand-logo {{
    display: block;
    width: clamp(40px, 5vw, 62px);
    height: clamp(40px, 5vw, 62px);
    flex: 0 0 auto;
}}
.splash-brand-name {{
    margin: 0;
    color: #f8fafc;
    font-size: clamp(1.55rem, 4vw, 2.8rem);
    font-weight: 800;
    letter-spacing: -0.045em;
    line-height: 1.1;
}}
.splash-brand-name span,
.splash-title span {{
    color: #22d3ee;
}}
.splash-art {{
    position: relative;
    align-self: center;
    width: min(100%, 760px);
    height: min(54vh, 410px);
    min-height: 220px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0;
}}
.splash-robot {{
    display: block;
    position: relative;
    z-index: 1;
    width: auto;
    height: 100%;
    max-width: min(82vw, 600px);
    object-fit: contain;
    filter: drop-shadow(0 0 20px rgba(14, 165, 233, 0.2));
}}
.splash-code-panel {{
    position: absolute;
    z-index: 2;
    left: 8%;
    top: 54%;
    width: clamp(74px, 10vw, 112px);
    height: clamp(44px, 6vw, 58px);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 9px;
    border: 1px solid rgba(96, 165, 250, 0.7);
    border-radius: 11px;
    background: linear-gradient(135deg, rgba(13, 47, 94, 0.93), rgba(5, 21, 52, 0.94));
    box-shadow: 0 0 18px rgba(14, 165, 233, 0.16), inset 0 1px 0 rgba(191, 219, 254, 0.12);
    color: #67e8f9;
}}
.splash-code-glyph {{
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: clamp(1.05rem, 2vw, 1.45rem);
    font-weight: 800;
    letter-spacing: -0.12em;
}}
.splash-code-lines {{
    display: grid;
    gap: 5px;
}}
.splash-code-lines i {{
    display: block;
    width: 24px;
    height: 3px;
    border-radius: 99px;
    background: #60a5fa;
}}
.splash-code-lines i:last-child {{
    width: 16px;
}}
.splash-laptop {{
    position: absolute;
    z-index: 3;
    left: 50%;
    bottom: 8%;
    width: min(34%, 196px);
    display: flex;
    flex-direction: column;
    align-items: center;
    transform: translateX(-50%);
    filter: drop-shadow(0 0 10px rgba(34, 211, 238, 0.18));
}}
.splash-laptop-screen {{
    width: 100%;
    min-height: clamp(38px, 6vh, 52px);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    border: 1px solid #48c9f4;
    border-bottom-color: #287ac2;
    border-radius: 7px 7px 2px 2px;
    background: linear-gradient(145deg, rgba(9, 28, 73, 0.98), rgba(4, 13, 39, 0.98));
    box-shadow: inset 0 0 16px rgba(37, 99, 235, 0.24);
}}
.splash-laptop-mark {{
    width: 20px;
    height: 20px;
    flex: 0 0 auto;
}}
.splash-laptop-name {{
    color: #f8fafc;
    font-size: clamp(0.44rem, 0.85vw, 0.62rem);
    font-weight: 700;
    white-space: nowrap;
}}
.splash-laptop-name span {{
    color: #22d3ee;
}}
.splash-laptop-base {{
    width: 112%;
    height: 7px;
    border: 1px solid #38bdf8;
    border-top: 0;
    border-radius: 0 0 10px 10px;
    background: linear-gradient(180deg, #173b70, #06132b);
    clip-path: polygon(3% 0, 97% 0, 100% 75%, 90% 100%, 10% 100%, 0 75%);
}}
.splash-loading {{
    width: min(100%, 590px);
    align-self: end;
    padding-bottom: clamp(20px, 4vh, 34px);
    text-align: center;
}}
.splash-title {{
    margin: 0;
    color: #f8fafc;
    font-size: clamp(1.55rem, 4.1vw, 2.65rem);
    font-weight: 800;
    letter-spacing: -0.035em;
    line-height: 1.15;
    text-align: center;
    text-shadow: 0 0 18px rgba(96, 165, 250, 0.12);
}}
.splash-subtitle {{
    margin: clamp(8px, 1.5vh, 13px) 0 clamp(22px, 3.5vh, 32px);
    color: #dbeafe;
    font-size: clamp(0.95rem, 2vw, 1.28rem);
    line-height: 1.4;
    text-align: center;
}}
.splash-progress {{
    position: relative;
    width: min(100%, 540px);
    height: 16px;
    margin: 0 auto;
    overflow: hidden;
    border: 2px solid rgba(59, 130, 246, 0.7);
    border-radius: 999px;
    background: rgba(7, 23, 57, 0.95);
    box-shadow: 0 0 13px rgba(37, 99, 235, 0.15), inset 0 1px 4px rgba(0, 0, 0, 0.58);
}}
.splash-progress::before {{
    content: "";
    position: absolute;
    top: 1px;
    bottom: 1px;
    left: 0;
    width: 42%;
    border-radius: 999px;
    background: linear-gradient(90deg, #0ea5e9 0%, #22d3ee 58%, #67e8f9 100%);
    box-shadow: 0 0 12px rgba(34, 211, 238, 0.72);
    animation: splash-progress 1.35s cubic-bezier(0.45, 0.05, 0.55, 0.95) infinite;
}}
.splash-wait {{
    margin: 12px 0 0;
    color: #dbeafe;
    font-size: clamp(0.86rem, 1.6vw, 1.02rem);
    line-height: 1.3;
    text-align: center;
}}
@keyframes splash-entrance {{
    from {{ opacity: 0; }}
    to {{ opacity: 1; }}
}}
@keyframes splash-exit {{
    to {{ opacity: 0; }}
}}
@keyframes splash-progress {{
    0% {{ transform: translateX(-115%); }}
    100% {{ transform: translateX(235%); }}
}}
@media (max-width: 600px) {{
    .splash-stage {{
        padding-right: 12px;
        padding-left: 12px;
        padding-bottom: max(20px, env(safe-area-inset-bottom));
    }}
    .splash-brand {{
        gap: 9px;
    }}
    .splash-art {{
        height: min(39vh, 310px);
        min-height: 195px;
    }}
    .splash-robot {{
        max-width: 82vw;
    }}
    .splash-code-panel {{
        left: 0;
        top: 59%;
        width: 66px;
        height: 40px;
        gap: 5px;
        border-radius: 8px;
    }}
    .splash-code-glyph {{
        font-size: 1rem;
    }}
    .splash-code-lines i {{
        width: 16px;
        height: 2px;
    }}
    .splash-code-lines i:last-child {{
        width: 11px;
    }}
    .splash-laptop {{
        bottom: 7%;
        width: 37%;
    }}
    .splash-laptop-screen {{
        min-height: 36px;
    }}
    .splash-laptop-name {{
        font-size: 0.4rem;
    }}
    .splash-laptop-screen svg {{
        width: 15px;
        height: 15px;
    }}
    .splash-loading {{
        padding-bottom: 3px;
    }}
    .splash-subtitle {{
        margin-bottom: 22px;
    }}
    .splash-progress {{
        height: 14px;
    }}
}}
@media (max-height: 620px) and (min-width: 601px) {{
    .splash-stage {{
        padding-top: 10px;
        padding-bottom: 14px;
    }}
    .splash-art {{
        height: 38vh;
        min-height: 190px;
    }}
    .splash-loading {{
        padding-bottom: 6px;
    }}
    .splash-subtitle {{
        margin-bottom: 14px;
    }}
}}
@media (prefers-reduced-motion: reduce) {{
    #is-splash-root,
    .splash-progress::before {{
        animation: none !important;
    }}
}}
</style>
<div id="is-splash-root" role="status" aria-live="polite">
    <svg class="splash-edge splash-edge-top" viewBox="0 0 470 175" preserveAspectRatio="none" aria-hidden="true">
        <defs>
            <linearGradient id="splashTopGlow" x1="0" y1="1" x2="0.9" y2="0">
                <stop offset="0" stop-color="#0284c7" stop-opacity="0.02"/>
                <stop offset="0.72" stop-color="#0ea5e9" stop-opacity="0.22"/>
                <stop offset="1" stop-color="#22d3ee" stop-opacity="0.58"/>
            </linearGradient>
            <pattern id="splashTopDots" width="9" height="9" patternUnits="userSpaceOnUse">
                <circle cx="1.4" cy="1.4" r="1" fill="#38bdf8" fill-opacity="0.42"/>
            </pattern>
        </defs>
        <path d="M0 0H350C260 28 224 74 157 108C98 138 45 151 0 151Z" fill="url(#splashTopGlow)"/>
        <path d="M0 0H350C260 28 224 74 157 108C98 138 45 151 0 151Z" fill="url(#splashTopDots)" opacity="0.72"/>
        <path d="M0 151C45 151 98 138 157 108C224 74 260 28 350 0" fill="none" stroke="#0ea5e9" stroke-opacity="0.7" stroke-width="1.4"/>
    </svg>
    <svg class="splash-edge splash-edge-bottom" viewBox="0 0 1440 170" preserveAspectRatio="none" aria-hidden="true">
        <defs>
            <linearGradient id="splashWaveLine" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stop-color="#2563eb" stop-opacity="0.5"/>
                <stop offset="0.5" stop-color="#0ea5e9" stop-opacity="0.62"/>
                <stop offset="1" stop-color="#22d3ee" stop-opacity="0.66"/>
            </linearGradient>
            <linearGradient id="splashWaveFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#075985" stop-opacity="0.14"/>
                <stop offset="1" stop-color="#020817" stop-opacity="0"/>
            </linearGradient>
            <pattern id="splashWaveDots" width="8" height="8" patternUnits="userSpaceOnUse">
                <circle cx="1" cy="1" r="0.9" fill="#38bdf8" fill-opacity="0.34"/>
            </pattern>
        </defs>
        <path d="M0 62C130 12 226 43 348 101S570 151 711 127s206-13 332-60 236-80 397-5V170H0Z" fill="url(#splashWaveFill)"/>
        <path d="M0 62C130 12 226 43 348 101S570 151 711 127s206-13 332-60 236-80 397-5V170H0Z" fill="url(#splashWaveDots)"/>
        <path d="M0 62C130 12 226 43 348 101S570 151 711 127s206-13 332-60 236-80 397-5" fill="none" stroke="url(#splashWaveLine)" stroke-width="2"/>
        <path d="M0 82C142 37 230 65 357 119s231 38 365 15 209-14 334-57 236-69 384-5" fill="none" stroke="url(#splashWaveLine)" stroke-opacity="0.48" stroke-width="1.2"/>
    </svg>
    <main class="splash-stage">
        <div class="splash-brand">
            {brand_logo}
            <p class="splash-brand-name">InterviewSense <span>AI</span></p>
        </div>
        <figure class="splash-art">
            <img class="splash-robot" src="{robot_artwork}" alt="InterviewSense AI robot with interview analysis panels"/>
            <div class="splash-code-panel" aria-hidden="true">
                <span class="splash-code-glyph">&lt;/&gt;</span>
                <span class="splash-code-lines"><i></i><i></i></span>
            </div>
            <div class="splash-laptop" aria-hidden="true">
                <div class="splash-laptop-screen">
                    {laptop_logo}
                    <span class="splash-laptop-name">InterviewSense <span>AI</span></span>
                </div>
                <div class="splash-laptop-base"></div>
            </div>
        </figure>
        <section class="splash-loading" aria-label="Loading InterviewSense AI">
            <h1 class="splash-title">Loading InterviewSense <span>AI</span>...</h1>
            <p class="splash-subtitle">Setting up your interview experience</p>
            <div class="splash-progress" role="progressbar" aria-label="Loading InterviewSense AI"></div>
            <p class="splash-wait">Please wait...</p>
        </section>
    </main>
</div>
""",
        unsafe_allow_html=True,
    )
    time.sleep(SPLASH_DURATION_SECONDS)
    st.session_state.splash_shown = True
    st.session_state.current_page = "public_landing"
    st.rerun()
