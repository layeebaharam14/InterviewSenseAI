"""Public-facing landing website for InterviewSense AI.

Matches the approved dark-navy futuristic landing-page design:
- Single unified fixed header: target logo + brand (left), radio-free text nav
  links Home / About / Features / Guidelines (center), glowing cyan-outlined
  pill "Let's Get Started ->" CTA (right).
- On Home: deep space-navy backdrop (background video hidden so there is ZERO
  duplicate robot!), subtle glowing dotted wave horizon at bottom, left hero
  column (purple AI badge, two-line heading, subtitle, description, blue-to-cyan
  gradient pill CTA + "Explore Features" pill), right seamless hero robot
  illustration (assets/hero_robot.png), and 4 horizontal cyan-bordered feature
  cards across the bottom.
- Zero authenticated user profile, Logout button, or private data exposed.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Optional

import streamlit as st

from src.interviewsense.utils.styling import scroll_to_top

PUBLIC_TABS = ("Home", "About", "Features", "Guidelines")

_BRAND_LOGO_SVG = """<svg width="30" height="30" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<circle cx="15" cy="17" r="11" stroke="#f43f5e" stroke-width="2.6"/>
<circle cx="15" cy="17" r="6.8" stroke="#f8fafc" stroke-width="2.2"/>
<circle cx="15" cy="17" r="2.8" fill="#38bdf8"/>
<path d="M16 16L26 6" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/>
<path d="M22.5 5.5L26 6L26.5 9.5" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""

_SPARKLE_SVG = """<svg width="14" height="14" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<path d="M12 2L14.2 8.8L21 11L14.2 13.2L12 20L9.8 13.2L3 11L9.8 8.8L12 2Z" fill="#7dd3fc"/>
<path d="M19 3L19.8 5.2L22 6L19.8 6.8L19 9L18.2 6.8L16 6L18.2 5.2L19 3Z" fill="#c084fc"/>
</svg>"""

_HERO_CARDS = (
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.67 0-8 1.34-8 4v2h10v-2c0-1.2.44-2.25 1.18-3.09C9.99 13.26 8.87 13 8 13Zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45v2h7v-2c0-2.66-5.33-4-8-4Z" fill="#38bdf8"/></svg>""",
        "Mock Interviews",
        "(HR &amp; Technical)",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none"><rect x="3" y="13" width="3.8" height="7" rx="1" fill="#38bdf8"/><rect x="10.1" y="9" width="3.8" height="11" rx="1" fill="#38bdf8"/><rect x="17.2" y="4" width="3.8" height="16" rx="1" fill="#7dd3fc"/></svg>""",
        "Performance",
        "Analysis",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none"><path d="M4 17l5-5 4 3 7-8" stroke="#38bdf8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M15.5 7H20v4.5" stroke="#7dd3fc" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Progress",
        "Tracking",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none"><rect x="5" y="3" width="14" height="18" rx="2.5" stroke="#38bdf8" stroke-width="2.2"/><path d="M9 8h6M9 12h6M9 16h4" stroke="#7dd3fc" stroke-width="2.1" stroke-linecap="round"/></svg>""",
        "Detailed",
        "PDF Reports",
    ),
)

_FEATURES = (
    ("💬", "HR Mock Interviews", "Guided 5-question behavioural simulation with spoken prompts, countdown timer, and structured delivery evaluation."),
    ("💻", "Technical Mock Interviews", "Practice across 12 technical domains with customizable skills, difficulty tiers, and 3 to 15 unique questions."),
    ("🎙️", "Audio Analysis", "Observable speech telemetry including word count, speaking rate (WPM), filler words, pauses, and fluency score."),
    ("📷", "Video-Based Visual Analysis", "OpenCV and MediaPipe framing cues covering face presence, gaze approximation, movement, and posture."),
    ("🧠", "Technical Answer Evaluation", "Deterministic rubric scoring across correctness, conceptual understanding, relevance, completeness, and clarity."),
    ("📊", "Performance Scoring & Feedback", "Clear overall scores, verdicts, strengths, improvement areas, and actionable recommendations."),
    ("📄", "PDF Report Generation", "Downloadable multi-page PyMuPDF reports for both HR and Technical interviews with full breakdowns."),
    ("🗂️", "Interview History", "Automatic, atomic saving of every completed session and its individual answers in SQLite."),
    ("📈", "Personal Progress Dashboard", "Dedicated analytics view showing total, HR, and Technical counts, averages, best, and latest scores."),
    ("🔁", "Graphs & Comparisons", "Chronological Altair score trends, score distribution, HR vs Technical comparison, and attempt deltas."),
    ("💡", "Data-Driven Insights", "Factual observations and next-step recommendations generated directly from your saved interview records."),
    ("🔐", "Authentication & Security", "Salted PBKDF2-HMAC-SHA256 login, protected routes, persistent idempotency, and strict user isolation."),
)


_FEAT_ICONS = {
    "hr": """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.7 0-8 1.3-8 4v2h10v-2c0-1.2.4-2.3 1.2-3.1-.4-.1-.8-.9-3.2-.9Zm8 0c-.3 0-.6 0-1 .1 1.2.8 2 2 2 3.4V19h7v-2c0-2.7-5.3-4-8-4Z" fill="#38bdf8"/></svg>""",
    "code": """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8.5 8L4 12l4.5 4M15.5 8L20 12l-4.5 4M13.5 5.5l-3 13" stroke="#7dd3fc" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "mic": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.2)"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
    "camera": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3" y="6" width="13" height="12" rx="2.5" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><path d="M16 10l5-3v10l-5-3v-4Z" stroke="#7dd3fc" stroke-width="2" stroke-linejoin="round" fill="rgba(56,189,248,0.2)"/></svg>""",
    "eval": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8 7l-4 5 4 5M16 7l4 5-4 5M13.5 5l-3 14" stroke="#a78bfa" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "star": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 2.8l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17l-5.6 3 1.1-6.2-4.5-4.4 6.2-.9L12 2.8Z" stroke="#a78bfa" stroke-width="2" stroke-linejoin="round" fill="rgba(167,139,250,0.2)"/></svg>""",
    "dash": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#818cf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#60a5fa"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#22d3ee"/></svg>""",
    "pdf": """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 3h8l4 4v14a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 21V4.5A1.5 1.5 0 0 1 6 3Z" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.14)"/><path d="M8.5 11h7M8.5 14.5h7M8.5 18h4.5" stroke="#c4b5fd" stroke-width="1.9" stroke-linecap="round"/></svg>""",
}

# Clearly illustrative score gauge (never displays a fabricated real-user score like 85%)
_ILLUSTRATIVE_GAUGE_SVG = """<svg class="feat-gauge-svg" width="142" height="142" viewBox="0 0 160 160" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Illustrative score gauge visual">
<defs>
<linearGradient id="featGaugeGrad" x1="0%" y1="100%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#22d3ee"/>
<stop offset="55%" stop-color="#3b82f6"/>
<stop offset="100%" stop-color="#a855f7"/>
</linearGradient>
<filter id="featGaugeGlow" x="-25%" y="-25%" width="150%" height="150%">
<feGaussianBlur stdDeviation="3.5" result="blur"/>
<feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>
<circle cx="80" cy="80" r="62" stroke="rgba(148,163,184,0.2)" stroke-width="12"/>
<path d="M36 124 A 62 62 0 1 1 134 50" stroke="url(#featGaugeGrad)" stroke-width="12" stroke-linecap="round" filter="url(#featGaugeGlow)"/>
<circle cx="80" cy="80" r="46" fill="rgba(6,18,46,0.68)" stroke="rgba(56,189,248,0.18)" stroke-width="1"/>
<text x="80" y="75" text-anchor="middle" font-family="Inter, sans-serif" font-size="19" font-weight="800" fill="#f8fafc">-- / 100</text>
<text x="80" y="96" text-anchor="middle" font-family="Inter, sans-serif" font-size="10.5" font-weight="600" fill="#7dd3fc">Sample Visual</text>
<text x="80" y="111" text-anchor="middle" font-family="Inter, sans-serif" font-size="9" font-weight="500" fill="#94a3b8">(Illustrative)</text>
</svg>"""


_GUIDE_ENV_CARDS = (
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 13a8 8 0 0 1 16 0" stroke="#38bdf8" stroke-width="2.2" stroke-linecap="round"/><rect x="3" y="13" width="4" height="7" rx="1.5" fill="#7dd3fc"/><rect x="17" y="13" width="4" height="7" rx="1.5" fill="#7dd3fc"/></svg>""",
        "Choose a Quiet Environment",
        "Choose a quiet environment with minimal background noise.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.22)"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" stroke="#c4b5fd" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Check Your Microphone",
        "Ensure your microphone is connected and working.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="10" r="6.5" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.18)"/><circle cx="12" cy="10" r="2.6" fill="#7dd3fc"/><path d="M7 20h10M10 16.5l-1 3.5M14 16.5l1 3.5" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Check Your Webcam",
        "Make sure your webcam is available for visual analysis.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M2.5 9.5a14 14 0 0 1 19 0M6 13a9 9 0 0 1 12 0M9.5 16.5a4.5 4.5 0 0 1 5 0" stroke="#38bdf8" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="19.5" r="1.4" fill="#7dd3fc"/></svg>""",
        "Stable Internet Connection",
        "Maintain a stable internet connection for speech recognition.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3l7.5 3.2v5.4c0 4.5-3.2 8.2-7.5 9.4-4.3-1.2-7.5-4.9-7.5-9.4V6.2L12 3Z" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.18)"/><path d="M8.8 12.2l2.3 2.3 4.3-4.6" stroke="#c4b5fd" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Allow Permissions",
        "Allow the necessary microphone and camera permissions.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8M20 16v2.5a1.5 1.5 0 0 1-1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="10" r="2.8" fill="#7dd3fc"/><path d="M7.5 17a4.5 4.5 0 0 1 9 0" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Camera Position",
        "Position your camera so your face is clearly visible.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9.5 18h5M10 21h4M12 3.5a5.5 5.5 0 0 0-3.3 9.9c.5.4.8 1 .9 1.6h4.8c.1-.6.4-1.2.9-1.6A5.5 5.5 0 0 0 12 3.5Z" stroke="#c4b5fd" stroke-width="2" fill="rgba(167,139,250,0.2)"/><path d="M12 1v1M4.5 4.5l.8.8M19.5 4.5l-.8.8M2 10h1M21 10h1" stroke="#a78bfa" stroke-width="1.8" stroke-linecap="round"/></svg>""",
        "Proper Lighting",
        "Ensure proper lighting.",
    ),
)

_GUIDE_TIPS_CARDS = (
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><path d="M3.5 9.5h17M8 3v4M16 3v4" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/><path d="M8 13.5h2M14 13.5h2M8 16.5h2" stroke="#bae6fd" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Be Consistent",
        "Practise regularly instead of preparing only once.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 19c0-7.5 4.5-13 14-14-1 9.5-6.5 14-14 14Z" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.22)" stroke-linejoin="round"/><path d="M5 19l8-8" stroke="#c4b5fd" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Be Natural",
        "Speak comfortably rather than memorising every answer.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3l9 4.5-9 4.5-9-4.5L12 3Z" fill="rgba(56,189,248,0.34)" stroke="#7dd3fc" stroke-width="1.8" stroke-linejoin="round"/><path d="M3 12l9 4.5 9-4.5M3 16.5L12 21l9-4.5" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Be Clear",
        "Structure your answers logically with relevant points.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3l7.5 3.2v5.4c0 4.5-3.2 8.2-7.5 9.4-4.3-1.2-7.5-4.9-7.5-9.4V6.2L12 3Z" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.18)"/><path d="M8.8 12.2l2.3 2.3 4.3-4.6" stroke="#7dd3fc" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Be Honest",
        "Give genuine answers based on your knowledge and experience.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="13" r="7.5" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.16)"/><circle cx="11" cy="13" r="4" stroke="#c4b5fd" stroke-width="1.8"/><circle cx="11" cy="13" r="1.4" fill="#e9d5ff"/><path d="M12 12l7.5-7.5M16.5 4.5h3v3" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Learn From Feedback",
        "Work on the improvement suggestions provided after each interview.",
    ),
    (
        """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#38bdf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#38bdf8"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#7dd3fc"/></svg>""",
        "Track Your Growth",
        "Compare previous attempts to understand your progress over time.",
    ),
)

_GUIDE_ANALYSIS_ROWS = (
    (_FEAT_ICONS["mic"], "Audio Analysis", "Speaking rate, word count, fillers, pauses and fluency indicators."),
    (_FEAT_ICONS["camera"], "Video Analysis", "Observable face, head-pose, gaze and posture-related indicators."),
    (_FEAT_ICONS["code"], "Technical Evaluation", "Relevance, correctness-related assessment, completeness and explanation quality."),
    (_FEAT_ICONS["star"], "Overall Feedback", "Scores, strengths and areas for improvement."),
)

_GUIDE_SEC_ICONS = {
    "env": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="5" y="4" width="14" height="17" rx="2" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.14)"/><path d="M9 4V2.5h6V4M9 12l2 2 4-4" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "mode": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="13" r="8" stroke="#38bdf8" stroke-width="2"/><circle cx="11" cy="13" r="4" stroke="#7dd3fc" stroke-width="1.8"/><path d="M12 12l7-7M16.5 5H19v2.5" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "play": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="9" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.14)"/><path d="M10 8.5l6 3.5-6 3.5v-7Z" fill="#7dd3fc"/></svg>""",
    "chart": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#38bdf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#38bdf8"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#7dd3fc"/></svg>""",
    "perf": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="12" width="3.8" height="8.5" rx="1" fill="#818cf8"/><rect x="10.1" y="8" width="3.8" height="12.5" rx="1" fill="#a78bfa"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#22d3ee"/></svg>""",
    "bulb": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9.5 18h5M10 21h4M12 3.5a5.5 5.5 0 0 0-3.3 9.9c.5.4.8 1 .9 1.6h4.8c.1-.6.4-1.2.9-1.6A5.5 5.5 0 0 0 12 3.5Z" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/></svg>""",
    "info": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="9.5" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><path d="M12 10.5v6M12 7.5h.01" stroke="#7dd3fc" stroke-width="2.4" stroke-linecap="round"/></svg>""",
    "laptop": """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="4" y="5" width="16" height="11" rx="2" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.18)"/><path d="M2 18.5h20" stroke="#7dd3fc" stroke-width="2.4" stroke-linecap="round"/></svg>""",
}


def _render_feat_bullets(items: tuple[str, ...]) -> str:
    return "".join(f"<li>{_CHECK_CIRCLE_SVG}<span>{item}</span></li>" for item in items)


@st.cache_data
def _load_asset_data_url(filename: str) -> Optional[str]:
    """Load an image asset under assets/ as a base64 data URL."""
    project_root = Path(__file__).resolve().parents[3]
    img_path = project_root / "assets" / filename
    if not img_path.exists():
        return None
    try:
        ext = img_path.suffix.lower().lstrip(".") or "png"
        mime = "jpeg" if ext in ("jpg", "jpeg") else ext
        encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
        return f"data:image/{mime};base64,{encoded}"
    except OSError:
        return None


def _load_hero_robot_data_url() -> Optional[str]:
    """Load the feathered hero robot artwork (assets/hero_robot.png) as a data URL."""
    return _load_asset_data_url("hero_robot.png")


_CHECK_CIRCLE_SVG = """<svg class="about-check-svg" width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="rgba(56,189,248,0.22)" stroke="#38bdf8" stroke-width="1.8"/><path d="M7.5 12.2l3 3 6-6.2" stroke="#7dd3fc" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>"""

_LIGHTBULB_SVG = """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.5.4.9 1.1 1 1.7l.1.5h5l.1-.5c.1-.6.5-1.3 1-1.7A6 6 0 0 0 12 3Z" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="rgba(56,189,248,0.16)"/><path d="M12 1v1M4.2 4.2l.8.8M19.8 4.2l-.8.8M2 10h1M21 10h1" stroke="#38bdf8" stroke-width="1.8" stroke-linecap="round"/></svg>"""

_WORKFLOW_STEPS = (
    (
        "1",
        """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M14.5 9.5a5.5 4.5 0 1 0-9.7 2.9L4 15.5l3.2-.8c.7.2 1.5.3 2.3.3 2.7 0 5-2 5-5.5Z" fill="#7dd3fc" opacity="0.9"/><path d="M15.5 9c3.1 0 5.5 2 5.5 4.4 0 1-.4 1.9-1.1 2.7l.6 2.4-2.5-.6c-.8.3-1.6.5-2.5.5-2.8 0-5.1-1.6-5.4-3.7" stroke="#38bdf8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="rgba(56,189,248,0.25)"/></svg>""",
        "Choose Interview Type",
        "Select an HR Mock Interview or a Technical Interview.",
    ),
    (
        "2",
        """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3" fill="#7dd3fc"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7" stroke="#38bdf8" stroke-width="2.2" stroke-linecap="round"/></svg>""",
        "Conduct the Interview",
        "Answer questions in an interactive interview environment.",
    ),
    (
        "3",
        """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3" y="4" width="18" height="13" rx="2.5" stroke="#7dd3fc" stroke-width="2" fill="rgba(56,189,248,0.14)"/><path d="M7 13l3.2-3.2 2.4 2.4L17 7.8" stroke="#7dd3fc" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M9 20h6M12 17v3" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Performance Analysis",
        "Analyse speech indicators, observable visual cues, and technical answer evaluation.",
    ),
    (
        "4",
        """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 3h8l4 4v14a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 21V4.5A1.5 1.5 0 0 1 6 3Z" fill="rgba(125,211,252,0.88)" stroke="#38bdf8" stroke-width="1.4"/><path d="M8.5 10h7M8.5 13.5h7M8.5 17h4.5" stroke="#0c4a6e" stroke-width="1.9" stroke-linecap="round"/></svg>""",
        "Results &amp; Feedback",
        "Review your performance score, feedback, and improvement areas.",
    ),
    (
        "5",
        """<svg width="34" height="34" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9h-9V3Z" fill="#38bdf8" opacity="0.9"/><path d="M14 2.5A8.5 8.5 0 0 1 21.5 10H14V2.5Z" fill="#bae6fd"/></svg>""",
        "Track Your Progress",
        "Compare attempts and monitor progress through the Personal Progress Dashboard.",
    ),
)

_WORKFLOW_ARROW_SVG = """<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 12h15M13.5 6.5L19.5 12l-6 5.5" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>"""

_ABOUT_DIFF_CARDS = (
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.7 0-8 1.3-8 4v2h10v-2c0-1.2.4-2.3 1.2-3.1-.4-.1-.8-.9-3.2-.9Zm8 0c-.3 0-.6 0-1 .1 1.2.8 2 2 2 3.4V19h7v-2c0-2.7-5.3-4-8-4Z" fill="#38bdf8"/></svg>""",
        "Interactive Interviews",
        "Separate HR and Technical mock interview experiences.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M3 12h2M6.5 8.5v7M10 5v14M13.5 8v8M17 10v4M20.5 12H21" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/></svg>""",
        "Multimodal Analysis",
        "Audio analysis and video-based visual analysis for a comprehensive evaluation.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3" y="14" width="3.5" height="6.5" rx="1" fill="#38bdf8"/><rect x="8.8" y="11" width="3.5" height="9.5" rx="1" fill="#38bdf8"/><rect x="14.6" y="7" width="3.5" height="13.5" rx="1" fill="#7dd3fc"/><path d="M4 11l5-4 4 2 7-5" stroke="#bae6fd" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Progress Tracking",
        "Personal interview history, score trends, and previous-attempt comparisons.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 2.5h8l4.5 4.5V20a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 20V4A1.5 1.5 0 0 1 6 2.5Z" fill="rgba(56,189,248,0.85)" stroke="#7dd3fc" stroke-width="1.2"/><text x="6.6" y="16" font-family="Inter, sans-serif" font-size="6.4" font-weight="800" fill="#03122b">PDF</text></svg>""",
        "Detailed Reports",
        "Downloadable interview performance reports in PDF format.",
    ),
)

_AUDIENCE_ITEMS = (
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 3L2 8l10 5 10-5-10-5Z" fill="rgba(56,189,248,0.3)" stroke="#38bdf8" stroke-width="2" stroke-linejoin="round"/><path d="M6 10.5V16c0 1.7 2.7 3 6 3s6-1.3 6-3v-5.5M22 9v6" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Engineering and college students preparing for placements.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3" y="7" width="18" height="13" rx="2.5" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.18)"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 12.5h18" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Fresh graduates preparing for job interviews.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="4" y="4" width="16" height="11" rx="2" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.18)"/><path d="M2 18.5h20M8 15.5l-1 3M16 15.5l1 3" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
        "Job seekers practising technical and HR questions.",
    ),
    (
        """<svg width="30" height="30" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="13" r="8" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.14)"/><circle cx="11" cy="13" r="4.5" stroke="#7dd3fc" stroke-width="1.8"/><circle cx="11" cy="13" r="1.5" fill="#bae6fd"/><path d="M12 12l8-8M17 4h3v3" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "Candidates who want to monitor and improve their interview performance.",
    ),
)


_ABOUT_CHALLENGE_MINI = (
    (
        """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.6 0-7 1.3-7 3.8V19h9v-2c0-1.1.4-2.1 1-2.9-.7-.1-1.9-.1-3-.1Zm8 0c-.3 0-.6 0-1 .1 1.1.8 1.9 1.9 1.9 3.3V19H23v-2.2c0-2.5-4.4-3.8-7-3.8Z" fill="#a78bfa"/></svg>""",
        "Opportunities<br/>to practise",
    ),
    (
        """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 2l3.5 6.5L12 13l-3.5-4.5L12 2Z" stroke="#c4b5fd" stroke-width="1.9" fill="rgba(167,139,250,0.22)"/><path d="M12 13l4 3-1 5-3-2-3 2-1-5 4-3Z" stroke="#38bdf8" stroke-width="1.8" fill="rgba(56,189,248,0.18)"/></svg>""",
        "Confidence<br/>when answering",
    ),
    (
        """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8A2.5 2.5 0 0 1 17.5 16H11l-4.5 4v-4H6.5A2.5 2.5 0 0 1 4 13.5v-8Z" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><path d="M8.5 9.5h.01M12 9.5h.01M15.5 9.5h.01" stroke="#7dd3fc" stroke-width="2.4" stroke-linecap="round"/></svg>""",
        "Detailed<br/>feedback",
    ),
    (
        """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="4" y="13" width="3.5" height="7" rx="1" fill="#818cf8"/><rect x="10.2" y="9" width="3.5" height="11" rx="1" fill="#60a5fa"/><rect x="16.4" y="5" width="3.5" height="15" rx="1" fill="#22d3ee"/></svg>""",
        "Understanding<br/>of communication",
    ),
    (
        """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="#a78bfa" stroke-width="2" fill="rgba(167,139,250,0.14)"/><path d="M3.5 9.5h17M8 3v4M16 3v4" stroke="#c4b5fd" stroke-width="2" stroke-linecap="round"/><path d="M8 14l2 2 4-4" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
        "A way to<br/>monitor progress",
    ),
)

_ABOUT_TIMELINE_STEPS = (
    ("1", "Choose Interview Type", "Select an HR Mock Interview or Technical Interview."),
    ("2", "Participate in the Interview", "Answer questions in an interactive interview environment."),
    ("3", "Performance Analysis", "Analyse speech-related indicators, observable visual cues and technical answers."),
    ("4", "Results and Feedback", "Receive scores, performance summaries and improvement suggestions."),
    ("5", "Track Your Progress", "Review previous interviews, compare attempts and monitor performance through the Personal Progress Dashboard."),
)

_ABOUT_SEC_ICONS = {
    "flag": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M5 21V4M5 4h11l-2.2 4.5L16 13H5" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="rgba(56,189,248,0.18)"/></svg>""",
    "gear": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="3.4" stroke="#7dd3fc" stroke-width="2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6" stroke="#38bdf8" stroke-width="2" stroke-linecap="round"/></svg>""",
    "diamond": """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6.5 4h11L21 9.5 12 20.5 3 9.5 6.5 4Z" stroke="#7dd3fc" stroke-width="2" stroke-linejoin="round" fill="rgba(56,189,248,0.18)"/><path d="M3 9.5h18M9 4l3 16.5L15 4" stroke="#38bdf8" stroke-width="1.4" opacity="0.75"/></svg>""",
    "people": """<svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.6 0-7 1.3-7 3.8V19h9v-2c0-1.1.4-2.1 1-2.9-.7-.1-1.9-.1-3-.1Zm8 0c-.3 0-.6 0-1 .1 1.1.8 1.9 1.9 1.9 3.3V19H23v-2.2c0-2.5-4.4-3.8-7-3.8Z" stroke="#818cf8" stroke-width="1.6" fill="rgba(129,140,248,0.16)"/></svg>""",
}


def _go_to_auth() -> None:
    st.session_state.splash_shown = True
    st.session_state.auth_flash_success = None
    st.session_state.current_page = "login"
    scroll_to_top()
    st.rerun()


def _switch_public_tab(tab_name: str) -> None:
    if tab_name in PUBLIC_TABS:
        st.session_state.public_tab = tab_name
        scroll_to_top()
        st.rerun()


def _inject_public_css(active_tab: str) -> None:
    raw_css = f"""
:root {{
    --is-bg-deep: #010617;
    --is-bg-navy: #040d26;
    --is-card-bg: rgba(8, 22, 52, 0.72);
    --is-card-hover: rgba(12, 30, 68, 0.88);
    --is-text: #f8fafc;
    --is-text-sub: #cbd5e1;
    --is-text-muted: #94a3b8;
    --is-cyan: #22d3ee;
    --is-blue: #3b82f6;
    --is-indigo: #4f6ef7;
    --is-border: rgba(56, 189, 248, 0.34);
    --is-border-strong: rgba(56, 189, 248, 0.7);
    --is-header-h: 68px;
}}

div[data-testid="stElementContainer"]:has(#public-landing-styles),
div[data-testid="stElementContainer"]:has(#top-anchor),
div[data-testid="stElementContainer"]:has(#bg-video),
div[data-testid="stElementContainer"]:has(#video-overlay),
div[data-testid="stElementContainer"]:has(style),
div[data-testid="stElementContainer"]:has([id^="st-scroll-trigger-"]) {{
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}}
div[data-testid="stElementContainer"]:has(#pub-bg-decor) {{
    position: absolute !important;
    height: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: visible !important;
}}

/* Hide the video robot on the public site so ONLY one crisp hero robot renders */
#bg-video,
#video-overlay {{
    display: none !important;
}}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
    background:
        radial-gradient(circle at 72% 44%, rgba(6, 182, 212, 0.14) 0%, rgba(2, 12, 38, 0) 42%),
        radial-gradient(circle at 22% 28%, rgba(79, 110, 247, 0.12) 0%, rgba(2, 8, 28, 0) 46%),
        radial-gradient(ellipse at 50% 100%, rgba(6, 182, 212, 0.22) 0%, rgba(59, 130, 246, 0.1) 30%, rgba(1, 6, 23, 0) 65%),
        linear-gradient(180deg, #02081c 0%, #030a22 55%, #010617 100%) !important;
    overflow-x: hidden !important;
}}

.main .block-container,
[data-testid="stMainBlockContainer"],
[data-testid="block-container"],
.block-container {{
    max-width: 1280px !important;
    width: 100% !important;
    min-height: 100vh !important;
    min-height: 100dvh !important;
    padding: calc(var(--is-header-h) + 1.25rem) clamp(1.25rem, 3.5vw, 3rem) 2rem clamp(1.25rem, 3.5vw, 3rem) !important;
    margin: 0 auto !important;
    background: transparent !important;
    animation: none !important;
    box-sizing: border-box !important;
    position: relative !important;
    z-index: auto !important;
}}

/* Clear default Streamlit button wrapper margins */
.st-key-public_header_bar .stButton,
.st-key-pub_hero_ctas .stButton,
.st-key-pub_cta_wrap .stButton {{
    margin: 0 !important;
    padding: 0 !important;
}}
.st-key-public_header_bar .stButton {{
    width: auto !important;
}}

/* Ambient subtle glowing bottom wave horizon */
.pub-wave-bg {{
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    height: 190px;
    z-index: 0;
    pointer-events: none;
    overflow: hidden;
}}
.pub-wave-bg svg {{
    width: 100%;
    height: 100%;
    display: block;
}}

/* =========================================================================
   1. UNIFIED FIXED HEADER (matches mockup)
   ========================================================================= */
.st-key-public_header_bar {{
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100vw !important;
    height: var(--is-header-h) !important;
    z-index: 1000000 !important;
    background: rgba(3, 10, 30, 0.86) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.16) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 clamp(1rem, 3.2vw, 3rem) !important;
    margin: 0 !important;
    box-sizing: border-box !important;
}}
div[data-testid="stLayoutWrapper"]:has(> .st-key-public_header_bar) {{
    position: absolute !important;
    top: 0 !important;
    width: 100% !important;
    height: 0 !important;
}}
.st-key-public_header_bar > div[data-testid="stVerticalBlock"],
.st-key-public_header_bar div[data-testid="stHorizontalBlock"],
.st-key-public_header_bar div[data-testid="stColumns"] {{
    width: 100% !important;
    max-width: 1280px !important;
    height: var(--is-header-h) !important;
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
}}
.st-key-public_header_bar [data-testid="stColumn"],
.st-key-public_header_bar div[data-testid="column"],
.st-key-public_header_bar [data-testid="stVerticalBlock"],
.st-key-public_header_bar [data-testid="stElementContainer"] {{
    display: flex !important;
    align-items: center !important;
    padding: 0 !important;
    margin: 0 !important;
    gap: 0 !important;
    min-width: 0 !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}}

/* Hide Streamlit auto heading-anchor links on public pages & ensure ONLY accent spans are cyan */
[data-testid="stHeaderActionElements"] {{
    display: none !important;
}}
.pub-hero-title > span[id],
.about-hero-title > span[id],
.feat-hero-title > span[id],
.about-why-title > span[id],
.about-card-heading > span[id],
.about-divider-title > span[id],
.about-audience-heading > span[id],
.about-cta-heading > span[id],
.guide-sec-title > span[id],
.about-left-head h2 > span[id] {{
    color: #ffffff !important;
    text-shadow: none !important;
}}
.pub-hero-title > span[id] > span,
.about-hero-title > span[id] > span,
.feat-hero-title > span[id] > span,
.about-why-title > span[id] > span,
.about-card-heading > span[id] > span,
.about-divider-title > span[id] > span,
.about-audience-heading > span[id] > span,
.about-cta-heading > span[id] > span,
.guide-sec-title > span[id] > span,
.about-left-head h2 > span[id] > span {{
    color: #22d3ee !important;
    text-shadow: 0 0 24px rgba(34, 211, 238, 0.5) !important;
}}
.pub-brand {{
    display: inline-flex;
    align-items: center;
    gap: 0.6rem;
    white-space: nowrap;
    font-size: 1.2rem;
    font-weight: 800;
    letter-spacing: -0.015em;
    color: #ffffff;
    line-height: 1;
    transform: translateY(-3px);
}}

/* Clean center text navigation links */
.st-key-pub_nav_group {{
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}}
.st-key-pub_nav_group > div[data-testid="stHorizontalBlock"] {{
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: center !important;
    gap: clamp(1rem, 2.8vw, 2.6rem) !important;
    width: auto !important;
    height: auto !important;
}}
.st-key-pub_nav_group [data-testid="stColumn"] {{
    flex: 0 0 auto !important;
    width: auto !important;
    justify-content: center !important;
}}
.st-key-pub_nav_group button {{
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    color: #e2e8f0 !important;
    font-size: 0.96rem !important;
    font-weight: 500 !important;
    text-transform: none !important;
    letter-spacing: 0.01em !important;
    padding: 0.45rem 0.25rem !important;
    margin: 0 !important;
    min-height: 2.2rem !important;
    height: 2.2rem !important;
    width: auto !important;
    max-width: none !important;
    white-space: nowrap !important;
    position: relative !important;
    transition: color 0.2s ease !important;
}}
.st-key-pub_nav_group button::after {{
    content: "";
    position: absolute;
    left: -6px;
    right: -6px;
    bottom: -1px;
    height: 2.5px;
    border-radius: 2px;
    background: linear-gradient(90deg, #0ea5e9, #22d3ee, #0ea5e9);
    box-shadow: 0 0 12px rgba(34, 211, 238, 0.85);
    transform: scaleX(0);
    opacity: 0;
    transition: transform 0.22s ease, opacity 0.22s ease;
}}
.st-key-pub_nav_group button:hover {{
    color: #ffffff !important;
    background: transparent !important;
    transform: none !important;
}}
.st-key-pub_nav_group button:hover::after {{
    transform: scaleX(1);
    opacity: 0.5;
}}
.st-key-pub_tab_{active_tab} button {{
    color: #22d3ee !important;
    font-weight: 600 !important;
}}
.st-key-pub_tab_{active_tab} button::after {{
    transform: scaleX(1) !important;
    opacity: 1 !important;
}}

/* Right Header Pill CTA: outlined glowing cyan pill */
.st-key-pub_header_cta {{
    display: flex !important;
    justify-content: flex-end !important;
    width: 100% !important;
}}
.st-key-pub_header_cta button {{
    background: rgba(6, 22, 48, 0.65) !important;
    border: 1.5px solid #22d3ee !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.9rem !important;
    font-weight: 600 !important;
    text-transform: none !important;
    letter-spacing: 0.01em !important;
    padding: 0 1.35rem !important;
    min-height: 2.5rem !important;
    height: 2.5rem !important;
    width: auto !important;
    max-width: none !important;
    margin: 0 !important;
    white-space: nowrap !important;
    box-shadow: 0 0 18px rgba(34, 211, 238, 0.28), inset 0 0 12px rgba(34, 211, 238, 0.1) !important;
    transition: all 0.2s ease !important;
}}
.st-key-pub_header_cta button:hover {{
    background: rgba(14, 116, 144, 0.35) !important;
    box-shadow: 0 0 24px rgba(34, 211, 238, 0.5), inset 0 0 14px rgba(34, 211, 238, 0.18) !important;
    transform: translateY(-1px) !important;
}}

/* =========================================================================
   2. HERO SECTION (2-column matching exact mockup)
   ========================================================================= */
.pub-animate {{
    animation: pubFadeIn 0.34s cubic-bezier(0.22, 1, 0.36, 1);
}}
@keyframes pubFadeIn {{
    from {{ opacity: 0; transform: translateY(10px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

.st-key-pub_hero_grid div[data-testid="stHorizontalBlock"],
.st-key-pub_hero_ctas div[data-testid="stHorizontalBlock"],
.st-key-pub_cta_wrap div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}}

.st-key-pub_hero_grid {{
    margin-top: clamp(0.4rem, 2.2vh, 1.8rem) !important;
    margin-bottom: clamp(1rem, 2.5vh, 1.9rem) !important;
}}
.st-key-pub_hero_grid [data-testid="stColumn"] {{
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
}}

/* Purple eyebrow pill */
.pub-pill-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    padding: 0.36rem 0.95rem;
    border-radius: 999px;
    background: rgba(30, 20, 62, 0.65);
    border: 1px solid rgba(139, 92, 246, 0.6);
    box-shadow: 0 0 18px rgba(139, 92, 246, 0.22);
    color: #e2e8f0;
    font-size: 0.84rem;
    font-weight: 600;
    margin-bottom: 1.1rem;
}}

/* Two-line bold Hero Heading */
.pub-hero-title {{
    font-size: clamp(2.55rem, 4.5vw, 3.85rem) !important;
    font-weight: 800 !important;
    letter-spacing: -0.025em !important;
    line-height: 1.08 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.85rem 0 !important;
    text-shadow: none !important;
}}
.pub-hero-title span {{
    color: #22d3ee !important;
    text-shadow: 0 0 26px rgba(34, 211, 238, 0.5) !important;
}}
.pub-hero-subtitle {{
    font-size: clamp(1.12rem, 1.9vw, 1.38rem) !important;
    font-weight: 700 !important;
    color: #f1f5f9 !important;
    text-align: left !important;
    margin: 0 0 0.95rem 0 !important;
}}
.pub-hero-desc {{
    font-size: 1rem !important;
    line-height: 1.62 !important;
    color: #cbd5e1 !important;
    text-align: left !important;
    max-width: 520px !important;
    margin: 0 0 1.65rem 0 !important;
}}

/* Hero CTA pills side-by-side */
.st-key-pub_hero_ctas {{
    max-width: 495px !important;
    width: 100% !important;
    margin: 0 !important;
}}
.st-key-pub_hero_ctas > div[data-testid="stHorizontalBlock"] {{
    gap: 0.95rem !important;
    align-items: center !important;
}}
.st-key-pub_hero_cta button,
.st-key-pub_section_cta button {{
    background: linear-gradient(90deg, #4b6bfb 0%, #06d6f9 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.95rem !important;
    font-weight: 800 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
    min-height: 54px !important;
    height: 54px !important;
    padding: 0 1.5rem !important;
    width: 100% !important;
    max-width: none !important;
    margin: 0 !important;
    white-space: nowrap !important;
    box-shadow: 0 8px 28px rgba(6, 182, 212, 0.42) !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease, filter 0.2s ease !important;
}}
.st-key-pub_hero_cta button:hover,
.st-key-pub_section_cta button:hover {{
    transform: translateY(-2px) !important;
    filter: brightness(1.07) !important;
    box-shadow: 0 12px 34px rgba(6, 214, 249, 0.6) !important;
}}
.st-key-pub_hero_explore button {{
    background: rgba(6, 16, 40, 0.72) !important;
    border: 1px solid rgba(148, 163, 184, 0.48) !important;
    border-radius: 999px !important;
    color: #f8fafc !important;
    font-size: 0.95rem !important;
    font-weight: 600 !important;
    text-transform: none !important;
    min-height: 54px !important;
    height: 54px !important;
    padding: 0 1.35rem !important;
    width: 100% !important;
    max-width: none !important;
    margin: 0 !important;
    white-space: nowrap !important;
    box-shadow: none !important;
    transition: all 0.2s ease !important;
}}
.st-key-pub_hero_explore button:hover {{
    background: rgba(14, 116, 144, 0.28) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    transform: translateY(-2px) !important;
}}

/* Right Column: single seamless robot illustration (zero box border!) */
.pub-robot-wrap {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    padding: 0;
    margin: 0;
    background: transparent;
    border: none;
}}
.pub-robot-wrap img {{
    width: 100%;
    max-width: 560px;
    height: auto;
    display: block;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    mix-blend-mode: screen;
    user-select: none;
    pointer-events: none;
}}

/* Bottom 4 horizontal feature highlight cards */
.pub-bottom-cards {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1.15rem;
    width: 100%;
    margin: 0.6rem auto 0 auto;
    position: relative;
    z-index: 3;
}}
.pub-hc-card {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.9rem;
    background: rgba(6, 20, 48, 0.78);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    min-height: 78px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.12);
    transition: border-color 0.22s ease, transform 0.22s ease, background 0.22s ease;
}}
.pub-hc-card:hover {{
    border-color: rgba(34, 211, 238, 0.78);
    background: rgba(10, 30, 68, 0.9);
    transform: translateY(-3px);
}}
.pub-hc-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.45));
}}
.pub-hc-text {{
    text-align: left;
    color: #f8fafc;
    font-size: 0.95rem;
    font-weight: 700;
    line-height: 1.3;
}}

/* =========================================================================
   3. ABOUT, FEATURES & GUIDELINES SECTIONS
   ========================================================================= */
.pub-section-header {{
    text-align: center;
    max-width: 760px;
    margin: 0.5rem auto 2rem auto;
}}
.pub-section-kicker {{
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #22d3ee;
    margin: 0 0 0.5rem 0;
    text-align: center;
}}
.pub-section-title {{
    font-size: clamp(1.9rem, 3.6vw, 2.65rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: center !important;
    margin: 0 0 0.65rem 0 !important;
}}
.pub-section-title span {{
    color: #22d3ee;
}}
.pub-section-sub {{
    font-size: 1rem !important;
    line-height: 1.65 !important;
    color: #cbd5e1 !important;
    text-align: center !important;
    max-width: 680px !important;
    margin: 0 auto !important;
}}
.pub-grid-2 {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.2rem;
    margin-bottom: 1.75rem;
}}
.pub-grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1.15rem;
    margin-bottom: 1.75rem;
}}
.pub-card {{
    background: var(--is-card-bg);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--is-border);
    border-radius: 14px;
    padding: 1.45rem 1.5rem;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
    display: flex;
    flex-direction: column;
    height: 100%;
    transition: border-color 0.22s ease, transform 0.22s ease, background 0.22s ease;
    text-align: left;
}}
.pub-card:hover {{
    border-color: var(--is-border-strong);
    background: var(--is-card-hover);
    transform: translateY(-3px);
}}
.pub-card-icon {{
    width: 42px;
    height: 42px;
    border-radius: 11px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.3);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.25rem;
    margin-bottom: 0.9rem;
}}
.pub-card-title {{
    color: #f8fafc;
    font-size: 1.06rem;
    font-weight: 700;
    margin: 0 0 0.5rem 0;
    text-align: left;
}}
.pub-card-text {{
    color: #cbd5e1 !important;
    font-size: 0.91rem !important;
    line-height: 1.62 !important;
    margin: 0 !important;
    text-align: left !important;
}}
.pub-guide-list {{
    margin: 0.35rem 0 0 0;
    padding-left: 1.2rem;
    color: #cbd5e1;
    font-size: 0.92rem;
    line-height: 1.78;
    text-align: left;
}}
.pub-cta-banner {{
    text-align: center;
    background: linear-gradient(145deg, rgba(10, 22, 46, 0.86), rgba(14, 48, 86, 0.48));
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 16px;
    padding: 1.55rem 1.8rem 1.2rem 1.8rem;
    margin: 0.6rem auto 1rem auto;
    max-width: 780px;
}}

/* =========================================================================
   ABOUT PAGE — GLASSMORPHISM, WORKFLOW, DIFFERENCE, AUDIENCE & FINAL CTA
   ========================================================================= */
.st-key-pub_about_hero {{
    margin-top: clamp(0.25rem, 1.4vh, 1rem) !important;
    margin-bottom: 0.6rem !important;
}}
.st-key-pub_about_hero [data-testid="stColumn"] {{
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
}}
.st-key-pub_about_hero div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}}
.about-hero-title {{
    font-size: clamp(1.6rem, 3.4vw, 2.8rem) !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em !important;
    line-height: 1.1 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 1rem 0 !important;
    text-shadow: none !important;
}}
.about-hero-title span {{
    color: #22d3ee !important;
    text-shadow: 0 0 24px rgba(34, 211, 238, 0.5) !important;
}}
.about-hero-p {{
    font-size: 0.99rem !important;
    line-height: 1.66 !important;
    color: #d6e2f0 !important;
    text-align: left !important;
    max-width: 600px !important;
    margin: 0 0 0.85rem 0 !important;
}}
.about-wave-divider {{
    width: 100%;
    height: 46px;
    margin: 0.1rem 0 1.45rem 0;
    overflow: hidden;
    pointer-events: none;
}}
.about-wave-divider svg {{
    width: 100%;
    height: 100%;
    display: block;
}}
.about-split-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.35rem;
    align-items: stretch;
    margin-bottom: 2.2rem;
}}
.about-glass-card {{
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.74) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 18px;
    padding: 1.7rem 1.75rem 1.55rem 1.75rem;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(125, 211, 252, 0.16);
    display: flex;
    flex-direction: column;
    height: 100%;
    transition: transform 0.26s ease, border-color 0.26s ease, box-shadow 0.26s ease, background 0.26s ease;
}}
.about-glass-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.78);
    background: linear-gradient(155deg, rgba(14, 34, 78, 0.88) 0%, rgba(7, 22, 54, 0.84) 100%);
    box-shadow: 0 20px 44px rgba(0, 0, 0, 0.48), 0 0 26px rgba(6, 182, 212, 0.24), inset 0 1px 0 rgba(186, 230, 253, 0.25);
}}
.about-card-heading {{
    font-size: clamp(1.3rem, 2vw, 1.58rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: center !important;
    margin: 0 0 1.05rem 0 !important;
    letter-spacing: -0.01em;
}}
.about-card-heading span {{
    color: #22d3ee !important;
}}
.about-card-body-row {{
    display: flex;
    align-items: center;
    gap: 1.1rem;
    flex: 1 1 auto;
}}
.about-card-copy {{
    flex: 1 1 auto;
    min-width: 0;
}}
.about-card-intro {{
    color: #e2e8f0 !important;
    font-size: 0.94rem !important;
    line-height: 1.55 !important;
    margin: 0 0 0.8rem 0 !important;
    text-align: left !important;
}}
.about-check-list {{
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.52rem;
}}
.about-check-list li {{
    display: flex;
    align-items: flex-start;
    gap: 0.58rem;
    color: #dce7f5;
    font-size: 0.91rem;
    line-height: 1.48;
    text-align: left;
}}
.about-check-svg {{
    flex-shrink: 0;
    margin-top: 2px;
    filter: drop-shadow(0 0 6px rgba(56, 189, 248, 0.4));
}}
.about-card-art {{
    flex: 0 0 140px;
    display: flex;
    align-items: center;
    justify-content: center;
}}
.about-card-art img {{
    width: 140px;
    max-width: 100%;
    height: auto;
    display: block;
    filter: drop-shadow(0 0 18px rgba(56, 189, 248, 0.45));
    user-select: none;
    pointer-events: none;
}}
.about-solution-strip {{
    display: flex;
    align-items: center;
    gap: 0.85rem;
    margin-top: 1.25rem;
    padding: 0.95rem 1.15rem;
    border-radius: 14px;
    background: linear-gradient(90deg, rgba(14, 48, 96, 0.62) 0%, rgba(10, 28, 66, 0.54) 100%);
    border: 1px solid rgba(56, 189, 248, 0.34);
    box-shadow: inset 0 1px 0 rgba(125, 211, 252, 0.14);
    transition: border-color 0.24s ease, box-shadow 0.24s ease;
}}
.about-glass-card:hover .about-solution-strip {{
    border-color: rgba(34, 211, 238, 0.62);
    box-shadow: 0 0 18px rgba(6, 182, 212, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.22);
}}
.about-sol-icon {{
    flex-shrink: 0;
    width: 40px;
    height: 40px;
    border-radius: 11px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.3);
    display: flex;
    align-items: center;
    justify-content: center;
}}
.about-sol-text {{
    margin: 0 !important;
    color: #e2e8f0 !important;
    font-size: 0.88rem !important;
    line-height: 1.52 !important;
    text-align: left !important;
}}
.about-sol-text strong {{
    color: #38bdf8;
}}
.about-divider-heading {{
    display: flex;
    align-items: center;
    gap: 1.15rem;
    margin: 0.4rem 0 1.4rem 0;
}}
.about-divider-line {{
    flex: 1 1 auto;
    height: 1.5px;
    background: linear-gradient(90deg, rgba(56, 189, 248, 0.08), rgba(34, 211, 238, 0.72), rgba(56, 189, 248, 0.08));
    box-shadow: 0 0 10px rgba(34, 211, 238, 0.35);
}}
.about-divider-title {{
    font-size: clamp(1.32rem, 2.2vw, 1.72rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    margin: 0 !important;
    white-space: nowrap;
    text-align: center !important;
    text-shadow: 0 0 18px rgba(56, 189, 248, 0.25);
}}
.about-divider-title span {{
    color: #22d3ee !important;
}}
.about-workflow-row {{
    display: flex;
    align-items: stretch;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 2.3rem;
}}
.about-wf-card {{
    flex: 1 1 0;
    min-width: 0;
    position: relative;
    background: linear-gradient(160deg, rgba(11, 28, 66, 0.78) 0%, rgba(5, 16, 40, 0.76) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 16px;
    padding: 1.35rem 1rem 1.2rem 1rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}}
.about-wf-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.82);
    background: linear-gradient(160deg, rgba(16, 38, 86, 0.9) 0%, rgba(8, 24, 58, 0.86) 100%);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.45), 0 0 22px rgba(6, 182, 212, 0.26);
}}
.about-wf-num {{
    position: absolute;
    top: 0.72rem;
    left: 0.75rem;
    width: 24px;
    height: 24px;
    border-radius: 999px;
    background: rgba(14, 116, 144, 0.25);
    border: 1px solid rgba(56, 189, 248, 0.6);
    color: #e0f2fe;
    font-size: 0.78rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 10px rgba(56, 189, 248, 0.28);
}}
.about-wf-icon {{
    margin: 0.7rem 0 0.85rem 0;
    display: flex;
    align-items: center;
    justify-content: center;
    height: 44px;
    filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.42));
}}
.about-wf-title {{
    color: #ffffff;
    font-size: 0.98rem;
    font-weight: 700;
    line-height: 1.3;
    margin: 0 0 0.48rem 0;
}}
.about-wf-desc {{
    color: #cbd5e1 !important;
    font-size: 0.82rem !important;
    line-height: 1.5 !important;
    margin: 0 !important;
    text-align: center !important;
}}
.about-wf-arrow {{
    flex: 0 0 auto;
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.6));
}}
.about-diff-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1.15rem;
    margin-bottom: 2.25rem;
}}
.about-diff-card {{
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.76) 0%, rgba(5, 16, 40, 0.72) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 16px;
    padding: 1.35rem 1.3rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}}
.about-diff-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.82);
    background: linear-gradient(155deg, rgba(15, 36, 82, 0.88) 0%, rgba(8, 24, 58, 0.84) 100%);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.24);
}}
.about-diff-icon {{
    width: 48px;
    height: 48px;
    border-radius: 12px;
    background: rgba(56, 189, 248, 0.1);
    border: 1px solid rgba(56, 189, 248, 0.28);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.9rem;
    filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.3));
}}
.about-diff-title {{
    color: #ffffff;
    font-size: 1.05rem;
    font-weight: 700;
    margin: 0 0 0.42rem 0;
    text-align: left;
}}
.about-diff-desc {{
    color: #cbd5e1 !important;
    font-size: 0.88rem !important;
    line-height: 1.54 !important;
    margin: 0 !important;
    text-align: left !important;
}}
.about-audience-panel {{
    background: linear-gradient(135deg, rgba(11, 28, 66, 0.78) 0%, rgba(6, 18, 44, 0.74) 55%, rgba(16, 40, 88, 0.68) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 20px;
    padding: 1.8rem 1.9rem 1.65rem 1.9rem;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(125, 211, 252, 0.16);
    margin-bottom: 1.8rem;
}}
.about-audience-heading {{
    font-size: clamp(1.38rem, 2.3vw, 1.8rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: center !important;
    margin: 0 0 1.45rem 0 !important;
}}
.about-audience-heading span {{
    color: #22d3ee !important;
}}
.about-audience-row {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    align-items: stretch;
}}
.about-audience-item {{
    padding: 0.65rem 1.25rem;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 0.7rem;
    border-right: 1px solid rgba(56, 189, 248, 0.2);
    border-radius: 12px;
    transition: transform 0.24s ease, background 0.24s ease, box-shadow 0.24s ease;
}}
.about-audience-item:last-child {{
    border-right: none;
}}
.about-audience-item:hover {{
    transform: translateY(-3px);
    background: rgba(56, 189, 248, 0.08);
    box-shadow: 0 10px 24px rgba(6, 182, 212, 0.14);
}}
.about-aud-icon {{
    width: 52px;
    height: 52px;
    border-radius: 14px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.34);
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.35));
}}
.about-aud-text {{
    color: #dce7f5 !important;
    font-size: 0.89rem !important;
    line-height: 1.5 !important;
    margin: 0 !important;
    text-align: center !important;
}}
.st-key-about_cta_shell {{
    background: linear-gradient(125deg, rgba(12, 34, 78, 0.82) 0%, rgba(7, 22, 54, 0.8) 55%, rgba(12, 54, 96, 0.72) 100%) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(34, 211, 238, 0.48) !important;
    border-radius: 20px !important;
    padding: 1.75rem 2.1rem !important;
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.45), 0 0 32px rgba(6, 182, 212, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.22) !important;
    margin: 0 0 1.2rem 0 !important;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease !important;
}}
.st-key-about_cta_shell:hover {{
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.82) !important;
    box-shadow: 0 22px 48px rgba(0, 0, 0, 0.5), 0 0 40px rgba(6, 182, 212, 0.3) !important;
}}
.st-key-about_cta_shell div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    align-items: center !important;
}}
.about-cta-heading {{
    color: #ffffff !important;
    font-size: clamp(1.32rem, 2.2vw, 1.72rem) !important;
    font-weight: 800 !important;
    margin: 0 !important;
    text-align: left !important;
}}
.about-cta-heading span {{
    color: #22d3ee !important;
}}
.st-key-about_cta_btn button {{
    background: linear-gradient(90deg, #4b6bfb 0%, #06d6f9 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.98rem !important;
    font-weight: 800 !important;
    letter-spacing: 0.02em !important;
    text-transform: none !important;
    min-height: 54px !important;
    height: 54px !important;
    padding: 0 2.1rem !important;
    width: auto !important;
    max-width: none !important;
    margin: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    white-space: nowrap !important;
    box-shadow: 0 8px 28px rgba(6, 182, 212, 0.45) !important;
    transition: transform 0.22s ease, box-shadow 0.22s ease, filter 0.22s ease !important;
}}
.st-key-about_cta_btn button:hover {{
    transform: translateY(-2px) !important;
    filter: brightness(1.07) !important;
    box-shadow: 0 12px 34px rgba(6, 214, 249, 0.65) !important;
}}
.st-key-about_cta_btn .stButton {{
    display: flex !important;
    justify-content: flex-end !important;
    margin: 0 !important;
}}

@media (max-width: 700px) {{
    .about-workflow-row {{
        flex-wrap: wrap;
        justify-content: center;
        gap: 0.95rem;
    }}
    .about-wf-card {{
        flex: 1 1 210px;
    }}
    .about-wf-arrow {{
        display: none;
    }}
    .about-diff-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .about-audience-row {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 0.75rem;
    }}
    .about-audience-item {{
        border-right: none;
    }}
}}
@media (max-width: 700px) {{
    .about-split-grid {{
        grid-template-columns: 1fr;
    }}
    .about-divider-title {{
        white-space: normal;
    }}
}}
@media (max-width: 900px) {{
    .about-hero-title {{
        font-size: clamp(1.35rem, 2.8vw, 2rem) !important;
    }}
    .about-hero-p {{
        font-size: 0.8rem !important;
        line-height: 1.45 !important;
    }}
    .about-card-intro,
    .about-check-list li {{
        font-size: 0.78rem !important;
        line-height: 1.4 !important;
    }}
}}
@media (max-width: 640px) {{
    .about-card-body-row {{
        flex-direction: column;
        align-items: flex-start;
    }}
    .about-card-art {{
        align-self: center;
    }}
    .about-diff-grid,
    .about-audience-row {{
        grid-template-columns: 1fr;
    }}
    .about-hero-title, .about-hero-p, .about-cta-heading {{
        text-align: center !important;
        margin-left: auto !important;
        margin-right: auto !important;
    }}
    .st-key-about_cta_btn .stButton {{
        justify-content: center !important;
    }}
    .st-key-about_cta_btn button {{
        margin: 0.6rem auto 0 auto !important;
    }}
}}
@media (prefers-reduced-motion: reduce) {{
    .about-glass-card,
    .about-wf-card,
    .about-diff-card,
    .about-audience-item,
    .about-solution-strip,
    .st-key-about_cta_shell,
    .st-key-about_cta_btn button,
    .pub-animate {{
        animation: none !important;
        transition: none !important;
        transform: none !important;
    }}
}}

/* =========================================================================
   FEATURES PAGE — HERO, 2-COLUMN GLASSMORPHISM CARDS & FINAL CTA
   ========================================================================= */
.st-key-pub_feat_hero {{
    margin-top: clamp(0.25rem, 1.3vh, 1rem) !important;
    margin-bottom: 0.45rem !important;
}}
.st-key-pub_feat_hero [data-testid="stColumn"] {{
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
}}
.st-key-pub_feat_hero div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}}
.feat-hero-title {{
    font-size: clamp(1.6rem, 3vw, 2.35rem) !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em !important;
    line-height: 1.12 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.9rem 0 !important;
    text-shadow: none !important;
}}
.feat-hero-title span {{
    color: #22d3ee !important;
    text-shadow: 0 0 24px rgba(34, 211, 238, 0.5) !important;
}}
.feat-hero-desc {{
    font-size: 0.99rem !important;
    line-height: 1.62 !important;
    color: #d6e2f0 !important;
    text-align: left !important;
    max-width: 540px !important;
    margin: 0 0 1.4rem 0 !important;
}}
.st-key-feat_hero_cta .stButton {{
    display: flex !important;
    justify-content: flex-start !important;
    margin: 0 !important;
}}
.st-key-feat_hero_cta button,
.st-key-feat_cta_btn button {{
    background: linear-gradient(90deg, #4b6bfb 0%, #06d6f9 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.96rem !important;
    font-weight: 800 !important;
    letter-spacing: 0.02em !important;
    text-transform: none !important;
    min-height: 52px !important;
    height: 52px !important;
    padding: 0 2rem !important;
    width: auto !important;
    max-width: none !important;
    margin: 0 !important;
    white-space: nowrap !important;
    box-shadow: 0 8px 28px rgba(6, 182, 212, 0.44) !important;
    transition: transform 0.24s ease, box-shadow 0.24s ease, filter 0.24s ease !important;
}}
.st-key-feat_hero_cta button:hover,
.st-key-feat_cta_btn button:hover {{
    transform: translateY(-2px) !important;
    filter: brightness(1.07) !important;
    box-shadow: 0 12px 34px rgba(6, 214, 249, 0.65) !important;
}}
.feat-section-sub {{
    color: #cbd5e1 !important;
    font-size: 0.97rem !important;
    text-align: center !important;
    margin: -0.95rem auto 1.35rem auto !important;
    max-width: 680px !important;
}}
.feat-grid-2 {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.3rem;
    align-items: stretch;
    margin-bottom: 1.35rem;
}}
.feat-grid-main {{
    margin-bottom: 2rem;
}}
.feat-card {{
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.74) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 18px;
    padding: 1.45rem 1.55rem 1.4rem 1.55rem;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    display: flex;
    flex-direction: column;
    height: 100%;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}}
.feat-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.8);
    background: linear-gradient(155deg, rgba(14, 34, 80, 0.88) 0%, rgba(7, 22, 54, 0.84) 100%);
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.48), 0 0 26px rgba(6, 182, 212, 0.24), inset 0 1px 0 rgba(186, 230, 253, 0.24);
}}
.feat-card-hr {{
    background: linear-gradient(135deg, rgba(18, 42, 92, 0.82) 0%, rgba(8, 22, 56, 0.78) 100%);
    border-color: rgba(96, 165, 250, 0.45);
}}
.feat-card-tech {{
    background: linear-gradient(135deg, rgba(16, 28, 72, 0.82) 0%, rgba(22, 20, 62, 0.78) 100%);
    border-color: rgba(129, 140, 248, 0.45);
}}
.feat-card-header {{
    display: flex;
    align-items: flex-start;
    gap: 0.9rem;
    margin-bottom: 0.95rem;
}}
.feat-icon-badge {{
    flex: 0 0 46px;
    width: 46px;
    height: 46px;
    border-radius: 13px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.34);
    display: flex;
    align-items: center;
    justify-content: center;
    filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.32));
    transition: transform 0.25s ease, border-color 0.25s ease;
}}
.feat-card:hover .feat-icon-badge {{
    transform: translateY(-2px);
    border-color: rgba(34, 211, 238, 0.72);
}}
.feat-card-titles {{
    flex: 1 1 auto;
    min-width: 0;
    text-align: left;
}}
.feat-card-title {{
    color: #ffffff;
    font-size: 1.24rem;
    font-weight: 800;
    line-height: 1.22;
    margin: 0 0 0.22rem 0;
    text-align: left;
}}
.feat-card-sub {{
    color: #cbd5e1 !important;
    font-size: 0.89rem !important;
    line-height: 1.45 !important;
    margin: 0 !important;
    text-align: left !important;
}}
.feat-card-body {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex: 1 1 auto;
}}
.feat-card-list-wrap {{
    flex: 1 1 auto;
    min-width: 0;
}}
.feat-card-art {{
    flex: 0 0 170px;
    display: flex;
    align-items: center;
    justify-content: center;
}}
.feat-card-art img {{
    width: 170px;
    max-width: 100%;
    height: auto;
    display: block;
    filter: drop-shadow(0 0 16px rgba(56, 189, 248, 0.34));
    transition: transform 0.26s ease, filter 0.26s ease;
    user-select: none;
    pointer-events: none;
}}
.feat-card:hover .feat-card-art img,
.feat-card:hover .feat-gauge-svg {{
    transform: translateY(-2px);
    filter: drop-shadow(0 0 22px rgba(56, 189, 248, 0.52));
}}
.feat-gauge-svg {{
    display: block;
    transition: transform 0.26s ease, filter 0.26s ease;
}}
.st-key-feat_cta_shell {{
    background: linear-gradient(120deg, rgba(16, 40, 88, 0.84) 0%, rgba(7, 22, 54, 0.82) 55%, rgba(14, 52, 98, 0.78) 100%) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(56, 189, 248, 0.48) !important;
    border-radius: 22px !important;
    padding: 1.55rem 2.2rem !important;
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.46), 0 0 34px rgba(6, 182, 212, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.22) !important;
    margin: 0.3rem 0 1.4rem 0 !important;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease !important;
}}
.st-key-feat_cta_shell:hover {{
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.84) !important;
    box-shadow: 0 22px 50px rgba(0, 0, 0, 0.5), 0 0 42px rgba(6, 182, 212, 0.32) !important;
}}
.st-key-feat_cta_shell div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    align-items: center !important;
}}
.feat-cta-target {{
    display: flex;
    align-items: center;
    justify-content: center;
    border-right: 1px solid rgba(56, 189, 248, 0.26);
    padding-right: 1.2rem;
}}
.feat-cta-target img {{
    width: 112px;
    max-width: 100%;
    height: auto;
    display: block;
    filter: drop-shadow(0 0 18px rgba(56, 189, 248, 0.48));
}}
.feat-cta-copy {{
    text-align: center;
    padding: 0 0.6rem;
}}
.feat-cta-title {{
    color: #ffffff !important;
    font-size: clamp(1.45rem, 2.5vw, 1.9rem) !important;
    font-weight: 800 !important;
    margin: 0 0 0.3rem 0 !important;
    text-align: center !important;
}}
.feat-cta-sub {{
    color: #d6e2f0 !important;
    font-size: 1rem !important;
    margin: 0 !important;
    text-align: center !important;
}}
.st-key-feat_cta_btn .stButton {{
    display: flex !important;
    justify-content: flex-end !important;
    margin: 0 !important;
}}

@media (max-width: 900px) {{
    .feat-card {{
        padding: 1.05rem;
    }}
    .feat-card-body {{
        gap: 0.65rem;
    }}
    .feat-card-art {{
        flex-basis: 120px;
    }}
    .feat-card-art img {{
        width: 120px;
    }}
    .feat-card-title {{
        font-size: 1.05rem;
    }}
}}
@media (max-width: 700px) {{
    .feat-grid-2 {{
        grid-template-columns: 1fr;
    }}
    .feat-cta-target {{
        border-right: none;
        padding-right: 0;
        margin-bottom: 0.4rem;
    }}
    .st-key-feat_cta_btn .stButton {{
        justify-content: center !important;
    }}
}}
@media (max-width: 640px) {{
    .feat-card-body {{
        flex-direction: column;
        align-items: flex-start;
    }}
    .feat-card-art {{
        align-self: center;
    }}
    .feat-hero-title, .feat-hero-desc {{
        text-align: center !important;
        margin-left: auto !important;
        margin-right: auto !important;
    }}
    .st-key-feat_hero_cta .stButton {{
        justify-content: center !important;
    }}
}}
@media (prefers-reduced-motion: reduce) {{
    .feat-card,
    .feat-icon-badge,
    .feat-card-art img,
    .feat-gauge-svg,
    .st-key-feat_cta_shell,
    .st-key-feat_hero_cta button,
    .st-key-feat_cta_btn button {{
        animation: none !important;
        transition: none !important;
        transform: none !important;
    }}
}}

/* =========================================================================
   GUIDELINES PAGE — ENV GRID, MODE/ANSWER, ANALYSIS TABLE, TIPS & CTA
   ========================================================================= */
.st-key-pub_guide_hero {{
    margin-top: clamp(0.2rem, 1.1vh, 0.85rem) !important;
    margin-bottom: 0.35rem !important;
}}
.st-key-pub_guide_hero [data-testid="stColumn"] {{
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
}}
.st-key-pub_guide_hero div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
}}
.guide-robot-wrap {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
}}
.st-key-about_cta_btn,
.st-key-feat_cta_btn,
.st-key-guide_cta_btn {{
    width: 100% !important;
    display: flex !important;
    justify-content: flex-end !important;
}}
.st-key-about_cta_btn .stButton,
.st-key-feat_cta_btn .stButton,
.st-key-guide_cta_btn .stButton {{
    width: auto !important;
    display: flex !important;
    justify-content: flex-end !important;
    margin: 0 !important;
}}
.guide-robot-wrap img {{
    width: 100%;
    max-width: 560px;
    height: auto;
    display: block;
    mix-blend-mode: screen;
    user-select: none;
    pointer-events: none;
}}
.st-key-guide_hero_cta .stButton {{
    display: flex !important;
    justify-content: flex-start !important;
    margin: 0 !important;
}}
.st-key-guide_hero_cta button,
.st-key-guide_cta_btn button {{
    background: linear-gradient(90deg, #4b6bfb 0%, #06d6f9 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.96rem !important;
    font-weight: 800 !important;
    letter-spacing: 0.02em !important;
    text-transform: none !important;
    min-height: 50px !important;
    height: 50px !important;
    padding: 0 2rem !important;
    width: auto !important;
    max-width: none !important;
    margin: 0 !important;
    white-space: nowrap !important;
    box-shadow: 0 8px 28px rgba(6, 182, 212, 0.44) !important;
    transition: transform 0.24s ease, box-shadow 0.24s ease, filter 0.24s ease !important;
}}
.st-key-guide_hero_cta button:hover,
.st-key-guide_cta_btn button:hover {{
    transform: translateY(-2px) !important;
    filter: brightness(1.07) !important;
    box-shadow: 0 12px 34px rgba(6, 214, 249, 0.65) !important;
}}
.guide-sec-head {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    margin: 0 0 0.2rem 0;
}}
.guide-sec-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.45));
}}
.guide-sec-title {{
    color: #ffffff !important;
    font-size: clamp(1.25rem, 2vw, 1.52rem) !important;
    font-weight: 800 !important;
    margin: 0 !important;
    text-align: left !important;
    line-height: 1.2 !important;
}}
.guide-sec-title span {{
    color: #22d3ee !important;
}}
.guide-sec-sub {{
    color: #cbd5e1 !important;
    font-size: 0.89rem !important;
    margin: 0 0 0.9rem 0 !important;
    text-align: left !important;
    line-height: 1.45 !important;
}}
.guide-env-grid {{
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 0.78rem;
    margin-bottom: 1.75rem;
}}
.guide-env-card,
.guide-tip-card {{
    background: linear-gradient(160deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.76) 100%);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 14px;
    padding: 1rem 0.78rem 0.95rem 0.78rem;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 0.5rem;
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease, background 0.24s ease;
}}
.guide-env-card:hover,
.guide-tip-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.82);
    background: linear-gradient(160deg, rgba(15, 36, 84, 0.9) 0%, rgba(8, 24, 58, 0.86) 100%);
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.25);
}}
.guide-mini-icon {{
    display: flex;
    align-items: center;
    justify-content: center;
    height: 34px;
    filter: drop-shadow(0 0 8px rgba(56, 189, 248, 0.4));
    transition: transform 0.24s ease;
}}
.guide-env-card:hover .guide-mini-icon,
.guide-tip-card:hover .guide-mini-icon {{
    transform: translateY(-2px);
}}
.guide-mini-title {{
    color: #f8fafc;
    font-size: 0.84rem;
    font-weight: 700;
    line-height: 1.28;
    margin: 0;
}}
.guide-mini-desc {{
    color: #cbd5e1 !important;
    font-size: 0.77rem !important;
    line-height: 1.42 !important;
    margin: 0 !important;
    text-align: center !important;
}}
.guide-two-col {{
    display: grid;
    grid-template-columns: 1.06fr 1fr;
    gap: 1.35rem;
    align-items: stretch;
    margin-bottom: 1.65rem;
}}
.guide-panel {{
    display: flex;
    flex-direction: column;
    height: 100%;
}}
.guide-mode-pair {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.95rem;
    flex: 1 1 auto;
}}
.guide-mode-card {{
    background: linear-gradient(155deg, rgba(12, 34, 78, 0.8) 0%, rgba(6, 18, 46, 0.78) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.42);
    border-radius: 16px;
    padding: 1.2rem 1.15rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease, background 0.24s ease;
}}
.guide-mode-card:hover {{
    transform: translateY(-4px);
    border-color: rgba(34, 211, 238, 0.84);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.46), 0 0 24px rgba(6, 182, 212, 0.26);
}}
.guide-mode-tech {{
    background: linear-gradient(155deg, rgba(22, 24, 68, 0.82) 0%, rgba(12, 16, 48, 0.8) 100%);
    border-color: rgba(139, 92, 246, 0.48);
}}
.guide-mode-tech:hover {{
    border-color: rgba(167, 139, 250, 0.86);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.46), 0 0 24px rgba(139, 92, 246, 0.26);
}}
.guide-mode-head {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    margin-bottom: 0.8rem;
}}
.guide-mode-title {{
    color: #ffffff;
    font-size: 1.05rem;
    font-weight: 800;
    margin: 0;
    text-align: left;
}}
.guide-glass-box {{
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.74) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 16px;
    padding: 1.25rem 1.35rem;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    display: flex;
    align-items: center;
    gap: 1rem;
    flex: 1 1 auto;
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease;
}}
.guide-glass-box:hover {{
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.76);
    box-shadow: 0 16px 38px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.2);
}}
.guide-box-art {{
    flex: 0 0 142px;
    display: flex;
    align-items: center;
    justify-content: center;
}}
.guide-box-art img {{
    width: 142px;
    max-width: 100%;
    height: auto;
    display: block;
    filter: drop-shadow(0 0 16px rgba(56, 189, 248, 0.4));
}}
.guide-table-wrap {{
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.74) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    flex: 1 1 auto;
}}
.guide-table {{
    width: 100%;
    border-collapse: collapse;
    margin: 0;
}}
.guide-table th {{
    background: rgba(14, 48, 96, 0.56);
    color: #e2e8f0;
    font-size: 0.86rem;
    font-weight: 700;
    text-align: left;
    padding: 0.78rem 1rem;
    border-bottom: 1px solid rgba(56, 189, 248, 0.32);
}}
.guide-table td {{
    padding: 0.8rem 1rem;
    color: #dce7f5;
    font-size: 0.87rem;
    line-height: 1.45;
    border-bottom: 1px solid rgba(56, 189, 248, 0.16);
    text-align: left;
    vertical-align: middle;
}}
.guide-table tr:last-child td {{
    border-bottom: none;
}}
.guide-table tbody tr {{
    transition: background 0.2s ease;
}}
.guide-table tbody tr:hover {{
    background: rgba(56, 189, 248, 0.1);
}}
.guide-table-label {{
    display: inline-flex;
    align-items: center;
    gap: 0.65rem;
    color: #f8fafc;
    font-weight: 700;
    white-space: nowrap;
}}
.guide-table-label svg {{
    width: 20px;
    height: 20px;
    flex-shrink: 0;
}}
.guide-note-strip {{
    display: flex;
    align-items: center;
    gap: 0.8rem;
    background: rgba(8, 22, 54, 0.72);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 12px;
    padding: 0.8rem 1.15rem;
    margin: -0.55rem 0 1.65rem 0;
    color: #d6e2f0;
    font-size: 0.86rem;
    line-height: 1.45;
}}
.guide-note-strip strong {{
    color: #38bdf8;
}}
.guide-tips-grid {{
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 0.9rem;
    margin-bottom: 1.45rem;
}}
.guide-tip-card {{
    padding: 1.15rem 0.95rem 1.1rem 0.95rem;
}}
.guide-tip-card .guide-mini-title {{
    font-size: 0.95rem;
}}
.guide-tip-card .guide-mini-desc {{
    font-size: 0.8rem !important;
}}
.guide-req-strip {{
    display: flex;
    align-items: center;
    gap: 1.25rem;
    background: linear-gradient(120deg, rgba(10, 28, 66, 0.8) 0%, rgba(6, 18, 44, 0.76) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.38);
    border-radius: 16px;
    padding: 1.1rem 1.5rem;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    margin-bottom: 1.45rem;
}}
.guide-req-left {{
    display: flex;
    align-items: center;
    gap: 0.9rem;
    flex: 0 0 auto;
    padding-right: 1.4rem;
    border-right: 1px solid rgba(56, 189, 248, 0.25);
}}
.guide-req-title {{
    color: #f8fafc;
    font-size: 1.06rem;
    font-weight: 800;
    margin: 0;
    white-space: nowrap;
}}
.guide-req-list {{
    flex: 1 1 auto;
    min-width: 0;
}}
.st-key-guide_cta_shell {{
    background: linear-gradient(120deg, rgba(22, 34, 88, 0.84) 0%, rgba(7, 22, 54, 0.82) 55%, rgba(14, 52, 98, 0.78) 100%) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(56, 189, 248, 0.48) !important;
    border-radius: 22px !important;
    padding: 1.55rem 2.2rem !important;
    box-shadow: 0 18px 46px rgba(0, 0, 0, 0.46), 0 0 34px rgba(6, 182, 212, 0.18), inset 0 1px 0 rgba(186, 230, 253, 0.22) !important;
    margin: 0.25rem 0 1.4rem 0 !important;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease !important;
}}
.st-key-guide_cta_shell:hover {{
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.84) !important;
    box-shadow: 0 22px 50px rgba(0, 0, 0, 0.5), 0 0 42px rgba(6, 182, 212, 0.32) !important;
}}
.st-key-guide_cta_shell div[data-testid="stHorizontalBlock"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    align-items: center !important;
}}
.st-key-guide_cta_btn .stButton {{
    display: flex !important;
    justify-content: flex-end !important;
    margin: 0 !important;
}}

@media (max-width: 760px) {{
    .guide-env-grid {{
        grid-template-columns: repeat(4, minmax(0, 1fr));
    }}
    .guide-tips-grid {{
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }}
    .guide-two-col {{
        grid-template-columns: 1fr;
    }}
}}
@media (max-width: 640px) {{
    .guide-env-grid,
    .guide-tips-grid,
    .guide-mode-pair {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .guide-req-strip {{
        flex-direction: column;
        align-items: flex-start;
    }}
    .guide-req-left {{
        border-right: none;
        padding-right: 0;
    }}
    .st-key-guide_cta_btn .stButton {{
        justify-content: center !important;
    }}
}}
@media (max-width: 560px) {{
    .guide-env-grid,
    .guide-tips-grid,
    .guide-mode-pair {{
        grid-template-columns: 1fr;
    }}
    .guide-glass-box {{
        flex-direction: column;
        align-items: flex-start;
    }}
    .guide-box-art {{
        align-self: center;
    }}
    .st-key-guide_hero_cta .stButton {{
        justify-content: center !important;
    }}
}}
@media (prefers-reduced-motion: reduce) {{
    .guide-env-card,
    .guide-tip-card,
    .guide-mode-card,
    .guide-glass-box,
    .guide-mini-icon,
    .st-key-guide_cta_shell,
    .st-key-guide_hero_cta button,
    .st-key-guide_cta_btn button {{
        animation: none !important;
        transition: none !important;
        transform: none !important;
    }}
}}

@media (max-width: 1024px) {{
    .pub-bottom-cards {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .pub-grid-3 {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
}}
@media (max-width: 700px) {{
    .pub-brand-text {{ display: none; }}
    .st-key-pub_nav_group > div[data-testid="stHorizontalBlock"] {{ gap: 0.7rem !important; }}
    .st-key-pub_nav_group button {{ font-size: 0.85rem !important; }}
    .st-key-pub_header_cta button {{ font-size: 0.78rem !important; padding: 0 0.8rem !important; }}
    .pub-hero-title, .pub-hero-subtitle, .pub-hero-desc {{ text-align: center !important; margin-left: auto !important; margin-right: auto !important; }}
    .pub-pill-badge {{ margin: 0 auto 1rem auto; }}
    .st-key-pub_hero_ctas {{ margin: 0 auto !important; }}
}}
/* Redesigned About v2 styles (matches latest approved reference) */
.about-why-wrap {{
    display: grid;
    grid-template-columns: 230px 1fr;
    gap: 1.4rem;
    align-items: center;
    background: linear-gradient(145deg, rgba(10, 26, 62, 0.78) 0%, rgba(5, 16, 40, 0.76) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 18px;
    padding: 1.5rem 1.75rem;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    margin-bottom: 1.65rem;
    transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
}}
.about-why-wrap:hover {{
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.78);
    box-shadow: 0 20px 44px rgba(0, 0, 0, 0.48), 0 0 28px rgba(6, 182, 212, 0.22);
}}
.about-why-art {{
    display: flex;
    align-items: center;
    justify-content: center;
}}
.about-why-art img {{
    width: 175px;
    max-width: 100%;
    height: auto;
    display: block;
    filter: drop-shadow(0 0 22px rgba(56, 189, 248, 0.48));
}}
.about-why-right {{
    min-width: 0;
}}
.about-why-title {{
    font-size: clamp(1.32rem, 2.1vw, 1.62rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.35rem 0 !important;
}}
.about-why-title span {{
    color: #22d3ee !important;
}}
.about-mini-grid {{
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.75rem;
    margin: 0.85rem 0 0.95rem 0;
}}
.about-mini-card {{
    background: linear-gradient(160deg, rgba(14, 34, 78, 0.78) 0%, rgba(7, 20, 50, 0.76) 100%);
    border: 1px solid rgba(96, 165, 250, 0.32);
    border-radius: 13px;
    padding: 0.9rem 0.65rem;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 0.5rem;
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
}}
.about-mini-card:hover {{
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.8);
    box-shadow: 0 10px 24px rgba(6, 182, 212, 0.22);
}}
.about-mini-label {{
    color: #e2e8f0;
    font-size: 0.8rem;
    font-weight: 600;
    line-height: 1.32;
}}
.about-timeline {{
    display: flex;
    flex-direction: column;
    gap: 0.88rem;
    position: relative;
    padding-left: 0.2rem;
    margin-top: 0.3rem;
}}
.about-timeline::before {{
    content: "";
    position: absolute;
    left: 17px;
    top: 18px;
    bottom: 18px;
    width: 2px;
    background: linear-gradient(180deg, #818cf8 0%, #3b82f6 50%, #22d3ee 100%);
    opacity: 0.65;
}}
.about-tl-item {{
    display: flex;
    align-items: flex-start;
    gap: 0.95rem;
    position: relative;
    z-index: 1;
    transition: transform 0.2s ease;
}}
.about-tl-item:hover {{
    transform: translateX(4px);
}}
.about-tl-num {{
    flex: 0 0 32px;
    width: 32px;
    height: 32px;
    border-radius: 999px;
    background: linear-gradient(135deg, #6366f1 0%, #0ea5e9 100%);
    color: #ffffff;
    font-size: 0.88rem;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 14px rgba(56, 189, 248, 0.45);
}}
.about-tl-copy {{
    text-align: left;
    min-width: 0;
}}
.about-tl-title {{
    color: #ffffff;
    font-size: 0.95rem;
    font-weight: 700;
    line-height: 1.25;
    margin: 0 0 0.14rem 0;
}}
.about-tl-desc {{
    color: #cbd5e1 !important;
    font-size: 0.84rem !important;
    line-height: 1.44 !important;
    margin: 0 !important;
    text-align: left !important;
}}
.about-left-head {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    margin: 0 0 0.85rem 0;
}}
.about-left-head h2 {{
    font-size: clamp(1.3rem, 2vw, 1.56rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    margin: 0 !important;
    text-align: left !important;
}}
.about-left-head h2 span {{
    color: #22d3ee !important;
}}
.about-hero-laptop img {{
    width: 100%;
    max-width: 500px;
    height: auto;
    display: block;
    mix-blend-mode: screen;
    filter: drop-shadow(0 0 24px rgba(56, 189, 248, 0.34));
    user-select: none;
    pointer-events: none;
}}
@media (max-width: 1024px) {{
    .about-why-wrap {{
        grid-template-columns: 160px minmax(0, 1fr);
        gap: 1rem;
        padding: 1.15rem 1.25rem;
    }}
    .about-mini-grid {{
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 0.5rem;
    }}
}}
@media (max-width: 700px) {{
    .about-why-wrap {{ grid-template-columns: 1fr; }}
    .about-mini-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
}}
@media (max-width: 640px) {{
    .about-mini-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .about-why-title {{ text-align: center !important; }}
}}
@media (max-width: 640px) {{
    .pub-bottom-cards, .pub-grid-2, .pub-grid-3 {{ grid-template-columns: 1fr; }}
}}"""
    compact_css = "\n".join(line.strip() for line in raw_css.splitlines() if line.strip())
    st.markdown(
        f'<style id="public-landing-styles">\n{compact_css}\n</style>',
        unsafe_allow_html=True,
    )

    # Ambient bottom dotted wave SVG
    st.markdown(
        """<div id="pub-bg-decor" class="pub-wave-bg" aria-hidden="true">
<svg viewBox="0 0 1440 200" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
<defs>
<linearGradient id="waveGlow1" x1="0%" y1="0%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#6366f1" stop-opacity="0.45"/>
<stop offset="40%" stop-color="#0ea5e9" stop-opacity="0.5"/>
<stop offset="100%" stop-color="#22d3ee" stop-opacity="0.55"/>
</linearGradient>
<linearGradient id="waveFill" x1="0%" y1="0%" x2="0%" y2="100%">
<stop offset="0%" stop-color="#0ea5e9" stop-opacity="0.22"/>
<stop offset="100%" stop-color="#010617" stop-opacity="0.02"/>
</linearGradient>
</defs>
<path d="M0,120 C240,190 480,60 720,125 C960,190 1200,70 1440,115 L1440,200 L0,200 Z" fill="url(#waveFill)"/>
<path d="M0,130 C260,65 520,185 780,118 C1040,52 1260,165 1440,112" stroke="url(#waveGlow1)" stroke-width="1.6" stroke-dasharray="2 6" fill="none"/>
<path d="M0,152 C280,95 560,200 840,136 C1120,75 1290,175 1440,132" stroke="url(#waveGlow1)" stroke-width="1.2" stroke-dasharray="2 7" fill="none" opacity="0.7"/>
</svg>
</div>""",
        unsafe_allow_html=True,
    )


def _render_public_header(active_tab: str) -> None:
    with st.container(key="public_header_bar"):
        col_brand, col_nav, col_cta = st.columns([2.4, 4.4, 2.2], vertical_alignment="center")
        with col_brand:
            st.markdown(
                f'<div class="pub-brand">{_BRAND_LOGO_SVG}'
                '<span class="pub-brand-text">InterviewSense AI</span></div>',
                unsafe_allow_html=True,
            )
        with col_nav:
            with st.container(key="pub_nav_group"):
                cols = st.columns(len(PUBLIC_TABS), vertical_alignment="center")
                for col, tab_name in zip(cols, PUBLIC_TABS):
                    with col:
                        with st.container(key=f"pub_tab_{tab_name}"):
                            if st.button(tab_name, key=f"btn_pub_nav_{tab_name.lower()}", type="secondary"):
                                if active_tab != tab_name:
                                    _switch_public_tab(tab_name)
        with col_cta:
            with st.container(key="pub_header_cta"):
                if st.button("Let's Get Started →", key="btn_pub_header_cta", type="primary"):
                    _go_to_auth()


def _render_bottom_cta(heading: str, subtitle: str, key_suffix: str) -> None:
    st.markdown(
        f"""
        <div class="pub-cta-banner">
            <h3 style="color:#ffffff; margin:0 0 0.35rem 0; font-size:1.25rem;">{heading}</h3>
            <p style="color:#cbd5e1; margin:0; font-size:0.94rem;">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="pub_cta_wrap"):
        _, c_mid, _ = st.columns([1.4, 1.4, 1.4])
        with c_mid:
            with st.container(key="pub_section_cta"):
                if st.button("LET'S GET STARTED →", key=f"btn_pub_cta_{key_suffix}", type="primary"):
                    _go_to_auth()


def _render_public_home() -> None:
    robot_url = _load_hero_robot_data_url()

    with st.container(key="pub_hero_grid"):
        col_left, col_right = st.columns([1.08, 1.0], gap="medium", vertical_alignment="center")
        with col_left:
            st.markdown(
                f"""<div class="pub-animate">
<div class="pub-pill-badge">{_SPARKLE_SVG}<span>AI Interview Platform</span></div>
<h1 class="pub-hero-title">Welcome to<br/>InterviewSense <span>AI</span></h1>
<div class="pub-hero-subtitle">Real-Time Interview Performance Analyzer</div>
<p class="pub-hero-desc">Practice HR and Technical interviews in a realistic environment, receive detailed performance analysis, and track your progress over time.</p>
</div>""",
                unsafe_allow_html=True,
            )

            with st.container(key="pub_hero_ctas"):
                c1, c2 = st.columns([1.18, 1.0], vertical_alignment="center")
                with c1:
                    with st.container(key="pub_hero_cta"):
                        if st.button("LET'S GET STARTED →", key="btn_pub_hero_start", type="primary"):
                            _go_to_auth()
                with c2:
                    with st.container(key="pub_hero_explore"):
                        if st.button("▷  Explore Features", key="btn_pub_hero_explore", type="secondary"):
                            _switch_public_tab("Features")

        with col_right:
            if robot_url:
                st.markdown(
                    f'<div class="pub-robot-wrap pub-animate"><img src="{robot_url}" alt="InterviewSense AI Robot Assistant"/></div>',
                    unsafe_allow_html=True,
                )

    cards_html = "".join(
        f'<div class="pub-hc-card"><div class="pub-hc-icon">{svg}</div><div class="pub-hc-text">{line1}<br/>{line2}</div></div>'
        for svg, line1, line2 in _HERO_CARDS
    )
    st.markdown(
        f'<div class="pub-bottom-cards pub-animate">{cards_html}</div>',
        unsafe_allow_html=True,
    )


def _render_public_about() -> None:
    laptop_url = _load_asset_data_url("about_hero_laptop.png") or _load_hero_robot_data_url()
    target_url = _load_asset_data_url("about_target.png")
    growth_url = _load_asset_data_url("about_growth_chart.png")

    # 1. ABOUT HERO SECTION
    with st.container(key="pub_about_hero"):
        col_left, col_right = st.columns([1.18, 0.96], gap="large", vertical_alignment="center")
        with col_left:
            st.markdown(
                f"""<div class="pub-animate">
<div class="pub-pill-badge">{_SPARKLE_SVG}<span>About InterviewSense AI</span></div>
<h1 class="about-hero-title">About InterviewSense <span>AI</span></h1>
<p class="about-hero-p">InterviewSense AI is an AI-based mock interview and performance analysis platform designed to help students and job seekers prepare for real-world interviews.</p>
<p class="about-hero-p">The platform provides interactive HR and Technical mock interviews, analyses candidates' responses using speech and visual indicators, evaluates technical answers, and generates detailed performance feedback. With interview history, personalised progress tracking, and downloadable PDF reports, InterviewSense AI helps candidates understand their performance and continuously improve their interview skills.</p>
</div>""",
                unsafe_allow_html=True,
            )
        with col_right:
            if laptop_url:
                st.markdown(
                    f'<div class="pub-robot-wrap about-hero-laptop pub-animate"><img src="{laptop_url}" alt="InterviewSense AI laptop and robot assistant"/></div>',
                    unsafe_allow_html=True,
                )

    st.markdown(
        """<div class="about-wave-divider" aria-hidden="true">
<svg viewBox="0 0 1280 56" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
<defs>
<linearGradient id="aboutWaveGrad" x1="0%" y1="0%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#6366f1" stop-opacity="0.15"/>
<stop offset="35%" stop-color="#0ea5e9" stop-opacity="0.65"/>
<stop offset="70%" stop-color="#22d3ee" stop-opacity="0.72"/>
<stop offset="100%" stop-color="#3b82f6" stop-opacity="0.18"/>
</linearGradient>
</defs>
<path d="M0,34 C220,8 440,52 680,26 C920,2 1100,48 1280,24" stroke="url(#aboutWaveGrad)" stroke-width="1.6" stroke-dasharray="2 6" fill="none"/>
<path d="M0,44 C260,18 520,56 760,34 C990,14 1140,46 1280,36" stroke="url(#aboutWaveGrad)" stroke-width="1.2" stroke-dasharray="2 7" fill="none" opacity="0.65"/>
</svg>
</div>""",
        unsafe_allow_html=True,
    )

    # 2. WHY WE BUILT INTERVIEWSENSE AI? (Target left + 5 mini-cards + Our solution strip)
    target_left_html = (
        f'<div class="about-why-art"><img src="{target_url}" alt="Glowing target objective"/></div>'
        if target_url
        else ""
    )
    mini_cards_html = "".join(
        f'<div class="about-mini-card"><div class="guide-mini-icon">{icon_svg}</div><div class="about-mini-label">{label}</div></div>'
        for icon_svg, label in _ABOUT_CHALLENGE_MINI
    )
    st.markdown(
        f"""<div class="about-why-wrap pub-animate">
{target_left_html}
<div class="about-why-right">
<h2 class="about-why-title">Why We Built <span>InterviewSense AI?</span></h2>
<p class="about-card-intro">Many students and job seekers face difficulties preparing for interviews because they lack:</p>
<div class="about-mini-grid">{mini_cards_html}</div>
<div class="about-solution-strip">
<div class="about-sol-icon">{_LIGHTBULB_SVG}</div>
<p class="about-sol-text"><strong>Our solution:</strong> InterviewSense AI brings interview practice and performance analysis together in one platform, allowing candidates to practise, evaluate their performance and identify areas that need improvement.</p>
</div>
</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 3. OUR OBJECTIVE (left) & 4. HOW IT WORKS? VERTICAL TIMELINE (right)
    growth_html = (
        f'<div class="about-card-art"><img src="{growth_url}" alt="Rising performance growth chart"/></div>'
        if growth_url
        else ""
    )
    timeline_html = "".join(
        f'<div class="about-tl-item"><div class="about-tl-num">{num}</div><div class="about-tl-copy"><div class="about-tl-title">{title}</div><p class="about-tl-desc">{desc}</p></div></div>'
        for num, title, desc in _ABOUT_TIMELINE_STEPS
    )
    st.markdown(
        f"""<div class="about-split-grid pub-animate">
<div class="about-glass-card">
<div class="about-left-head">{_ABOUT_SEC_ICONS["flag"]}<h2>Our <span>Objective</span></h2></div>
<div class="about-card-body-row">
<div class="about-card-copy">
<p class="about-card-intro">To provide an interactive and accessible interview preparation environment that helps candidates:</p>
<ul class="about-check-list">
<li>{_CHECK_CIRCLE_SVG}<span>Improve interview communication.</span></li>
<li>{_CHECK_CIRCLE_SVG}<span>Practise HR and Technical questions.</span></li>
<li>{_CHECK_CIRCLE_SVG}<span>Understand their strengths and weaknesses.</span></li>
<li>{_CHECK_CIRCLE_SVG}<span>Receive structured performance feedback.</span></li>
<li>{_CHECK_CIRCLE_SVG}<span>Monitor their progress across multiple attempts.</span></li>
<li>{_CHECK_CIRCLE_SVG}<span>Prepare more effectively for real-world interviews.</span></li>
</ul>
</div>
{growth_html}
</div>
</div>
<div class="about-glass-card">
<div class="about-left-head">{_ABOUT_SEC_ICONS["gear"]}<h2>How It <span>Works?</span></h2></div>
<div class="about-timeline">{timeline_html}</div>
</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 5. WHAT MAKES INTERVIEWSENSE AI DIFFERENT?
    diff_html = "".join(
        f'<div class="about-diff-card">'
        f'<div class="about-diff-icon">{icon_svg}</div>'
        f'<div class="about-diff-title">{title}</div>'
        f'<p class="about-diff-desc">{desc}</p>'
        f'</div>'
        for icon_svg, title, desc in _ABOUT_DIFF_CARDS
    )
    st.markdown(
        f"""<div class="pub-animate">
<div class="about-divider-heading">
<div class="about-divider-line"></div>
<h2 class="about-divider-title" style="display:inline-flex;align-items:center;gap:0.55rem;">{_ABOUT_SEC_ICONS["diamond"]}<span>What Makes InterviewSense <span style="color:#22d3ee;">AI</span> Different?</span></h2>
<div class="about-divider-line"></div>
</div>
<div class="about-diff-grid">{diff_html}</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 6. DESIGNED FOR ASPIRING PROFESSIONALS
    audience_html = "".join(
        f'<div class="about-audience-item">'
        f'<div class="about-aud-icon">{icon_svg}</div>'
        f'<p class="about-aud-text">{text}</p>'
        f'</div>'
        for icon_svg, text in _AUDIENCE_ITEMS
    )
    st.markdown(
        f"""<div class="about-audience-panel pub-animate">
<div class="about-left-head" style="justify-content:center;margin-bottom:1.25rem;">{_ABOUT_SEC_ICONS["people"]}<h2>Designed for <span>Aspiring Professionals</span></h2></div>
<div class="about-audience-row">{audience_html}</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 7. FINAL CALL-TO-ACTION
    with st.container(key="about_cta_shell"):
        c_text, c_btn = st.columns([1.8, 1.0], vertical_alignment="center")
        with c_text:
            st.markdown(
                '<h3 class="about-cta-heading">Ready to improve your <span>interview skills?</span></h3>',
                unsafe_allow_html=True,
            )
        with c_btn:
            with st.container(key="about_cta_btn"):
                if st.button("Let's Get Started →", key="btn_pub_cta_about", type="primary"):
                    _go_to_auth()


def _render_feat_card(
    icon_svg: str,
    title: str,
    subtitle: str,
    bullets: tuple[str, ...],
    art_html: str,
    extra_class: str = "",
) -> str:
    sub_html = f'<p class="feat-card-sub">{subtitle}</p>' if subtitle else ""
    cls = f"feat-card {extra_class}".strip()
    return (
        f'<div class="{cls}">'
        f'<div class="feat-card-header">'
        f'<div class="feat-icon-badge">{icon_svg}</div>'
        f'<div class="feat-card-titles">'
        f'<div class="feat-card-title">{title}</div>'
        f'{sub_html}'
        f'</div>'
        f'</div>'
        f'<div class="feat-card-body">'
        f'<div class="feat-card-list-wrap"><ul class="about-check-list">{_render_feat_bullets(bullets)}</ul></div>'
        f'<div class="feat-card-art">{art_html}</div>'
        f'</div>'
        f'</div>'
    )


def _render_public_features() -> None:
    robot_url = _load_hero_robot_data_url()
    target_url = _load_asset_data_url("about_target.png")

    def _img_tag(filename: str, alt: str) -> str:
        url = _load_asset_data_url(filename)
        return f'<img src="{url}" alt="{alt}"/>' if url else ""

    # 3. HERO SECTION
    with st.container(key="pub_feat_hero"):
        col_left, col_right = st.columns([1.18, 0.96], gap="large", vertical_alignment="center")
        with col_left:
            st.markdown(
                f"""<div class="pub-animate">
<div class="pub-pill-badge">{_SPARKLE_SVG}<span>Explore Our Capabilities</span></div>
<h1 class="feat-hero-title">Powerful Features for<br/>Smarter Interview <span>Preparation</span></h1>
<p class="feat-hero-desc">Everything you need to practise interviews, analyse your performance, identify improvement areas, and track your journey towards interview success — all in one platform.</p>
</div>""",
                unsafe_allow_html=True,
            )
            with st.container(key="feat_hero_cta"):
                if st.button("Let's Get Started →", key="btn_pub_feat_hero_cta", type="primary"):
                    _go_to_auth()
        with col_right:
            if robot_url:
                st.markdown(
                    f'<div class="pub-robot-wrap pub-animate"><img src="{robot_url}" alt="InterviewSense AI Robot Assistant"/></div>',
                    unsafe_allow_html=True,
                )

    # Subtle glowing dotted-wave separator
    st.markdown(
        """<div class="about-wave-divider" aria-hidden="true">
<svg viewBox="0 0 1280 56" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
<defs>
<linearGradient id="featWaveGrad" x1="0%" y1="0%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#6366f1" stop-opacity="0.18"/>
<stop offset="35%" stop-color="#0ea5e9" stop-opacity="0.65"/>
<stop offset="70%" stop-color="#22d3ee" stop-opacity="0.72"/>
<stop offset="100%" stop-color="#3b82f6" stop-opacity="0.18"/>
</linearGradient>
</defs>
<path d="M0,34 C220,8 440,52 680,26 C920,2 1100,48 1280,24" stroke="url(#featWaveGrad)" stroke-width="1.6" stroke-dasharray="2 6" fill="none"/>
<path d="M0,44 C260,18 520,56 760,34 C990,14 1140,46 1280,36" stroke="url(#featWaveGrad)" stroke-width="1.2" stroke-dasharray="2 7" fill="none" opacity="0.65"/>
</svg>
</div>""",
        unsafe_allow_html=True,
    )

    # 4. INTERACTIVE MOCK INTERVIEWS (2 side-by-side cards)
    hr_card = _render_feat_card(
        _FEAT_ICONS["hr"],
        "HR Mock Interview",
        "",
        (
            "Practise behavioural and general interview questions.",
            "Answer questions in an interactive environment.",
            "Receive communication and presentation-related feedback.",
        ),
        _img_tag("feat_hr.png", "HR mock interview laptop interface"),
        extra_class="feat-card-hr",
    )
    tech_card = _render_feat_card(
        _FEAT_ICONS["code"],
        "Technical Interview",
        "",
        (
            "Select technical domains and skills.",
            "Practise questions at different difficulty levels.",
            "Review and submit answers.",
            "Receive concept-based evaluation and feedback.",
        ),
        _img_tag("feat_tech.png", "Technical interview coding laptop interface"),
        extra_class="feat-card-tech",
    )
    st.markdown(
        f"""<div class="pub-animate">
<div class="about-divider-heading">
<div class="about-divider-line"></div>
<h2 class="about-divider-title">Interactive <span>Mock Interviews</span></h2>
<div class="about-divider-line"></div>
</div>
<p class="feat-section-sub">Practise real interview scenarios with interactive HR and Technical interviews.</p>
<div class="feat-grid-2">{hr_card}{tech_card}</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 5–10. SIX CORE FEATURE CARDS (3 rows x 2 cols, equal height)
    audio_card = _render_feat_card(
        _FEAT_ICONS["mic"],
        "Audio Analysis",
        "Understand your speaking performance through detailed speech analysis.",
        (
            "Speech-to-text transcription",
            "Word count &amp; speaking rate (WPM)",
            "Filler-word detection",
            "Pause-related indicators",
            "Fluency measurements",
        ),
        _img_tag("feat_audio.png", "Audio waveform and microphone analysis interface"),
    )
    video_card = _render_feat_card(
        _FEAT_ICONS["camera"],
        "Video-Based Visual Analysis",
        "Analyse your visual presentation using observable indicators.",
        (
            "Face and landmark detection",
            "Head-pose indicators",
            "Gaze and iris-related indicators",
            "Posture-related observations",
            "Visual feedback during interview analysis",
        ),
        _img_tag("feat_video.png", "Webcam and computer vision framing interface"),
    )
    eval_card = _render_feat_card(
        _FEAT_ICONS["eval"],
        "Technical Answer Evaluation",
        "Evaluate your technical knowledge with concept-based analysis.",
        (
            "Concept-based answer matching",
            "Answer relevance and correctness",
            "Completeness and explanation quality",
            "Identification of missing concepts",
            "Skill-wise performance feedback",
        ),
        _img_tag("feat_eval.png", "Technical code and rubric evaluation interface"),
    )
    scoring_card = _render_feat_card(
        _FEAT_ICONS["star"],
        "Performance Scoring &amp; Feedback",
        "Turn every answer into an opportunity to improve.",
        (
            "Overall interview score",
            "Individual technical question scores",
            "Performance summaries",
            "Identified strengths",
            "Improvement suggestions and feedback",
        ),
        _ILLUSTRATIVE_GAUGE_SVG,
    )
    dash_card = _render_feat_card(
        _FEAT_ICONS["dash"],
        "Personal Progress Dashboard",
        "Track your interview journey and see real improvement over time.",
        (
            "Complete interview history",
            "Overall performance statistics",
            "Score trend graphs",
            "HR vs Technical comparisons",
            "Previous-attempt comparisons",
            "Personalised observations &amp; recommendations",
        ),
        _img_tag("feat_dash.png", "Personal progress dashboard trend chart"),
    )
    pdf_card = _render_feat_card(
        _FEAT_ICONS["pdf"],
        "Downloadable PDF Reports",
        "Take your results with you in a structured report format.",
        (
            "Downloadable HR interview reports",
            "Downloadable Technical interview reports",
            "Performance scores and question details",
            "Feedback and improvement suggestions",
            "Structured and easy-to-read PDF reports",
        ),
        _img_tag("feat_pdf.png", "Downloadable PDF interview report"),
    )

    st.markdown(
        f"""<div class="feat-grid-2 feat-grid-main pub-animate">
{audio_card}{video_card}{eval_card}{scoring_card}{dash_card}{pdf_card}
</div>""",
        unsafe_allow_html=True,
    )

    # 11. FINAL CTA BANNER
    with st.container(key="feat_cta_shell"):
        c_art, c_copy, c_btn = st.columns([0.85, 2.2, 1.15], vertical_alignment="center")
        with c_art:
            if target_url:
                st.markdown(
                    f'<div class="feat-cta-target"><img src="{target_url}" alt="Glowing target goal"/></div>',
                    unsafe_allow_html=True,
                )
        with c_copy:
            st.markdown(
                """<div class="feat-cta-copy">
<h3 class="feat-cta-title">Your Next Interview Starts Here.</h3>
<p class="feat-cta-sub">Practise. Analyse. Improve. Succeed.</p>
</div>""",
                unsafe_allow_html=True,
            )
        with c_btn:
            with st.container(key="feat_cta_btn"):
                if st.button("Let's Get Started →", key="btn_pub_cta_features", type="primary"):
                    _go_to_auth()


def _render_public_guidelines() -> None:
    guide_robot_url = _load_asset_data_url("guide_robot.png")
    hr_art_url = _load_asset_data_url("feat_hr.png")
    report_art_url = _load_asset_data_url("guide_report.png")
    target_url = _load_asset_data_url("about_target.png")

    # 3. HERO SECTION – YOUR INTERVIEW GUIDE
    with st.container(key="pub_guide_hero"):
        col_left, col_right = st.columns([1.15, 1.0], gap="large", vertical_alignment="center")
        with col_left:
            st.markdown(
                f"""<div class="pub-animate">
<div class="pub-pill-badge">{_SPARKLE_SVG}<span>Your Interview Guide</span></div>
<h1 class="feat-hero-title">Get Ready for Your Best<br/>Interview <span>Experience</span></h1>
<p class="feat-hero-desc">Follow these simple guidelines to make the most of InterviewSense AI, practise confidently, and receive meaningful performance feedback.</p>
</div>""",
                unsafe_allow_html=True,
            )
            with st.container(key="guide_hero_cta"):
                if st.button("Let's Get Started →", key="btn_pub_guide_hero_cta", type="primary"):
                    _go_to_auth()
        with col_right:
            if guide_robot_url:
                st.markdown(
                    f'<div class="guide-robot-wrap pub-animate"><img src="{guide_robot_url}" alt="InterviewSense AI robot holding guidelines book and checklist"/></div>',
                    unsafe_allow_html=True,
                )

    st.markdown(
        """<div class="about-wave-divider" aria-hidden="true">
<svg viewBox="0 0 1280 56" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
<defs>
<linearGradient id="guideWaveGrad" x1="0%" y1="0%" x2="100%" y2="0%">
<stop offset="0%" stop-color="#6366f1" stop-opacity="0.18"/>
<stop offset="35%" stop-color="#0ea5e9" stop-opacity="0.65"/>
<stop offset="70%" stop-color="#22d3ee" stop-opacity="0.72"/>
<stop offset="100%" stop-color="#3b82f6" stop-opacity="0.18"/>
</linearGradient>
</defs>
<path d="M0,34 C220,8 440,52 680,26 C920,2 1100,48 1280,24" stroke="url(#guideWaveGrad)" stroke-width="1.6" stroke-dasharray="2 6" fill="none"/>
<path d="M0,44 C260,18 520,56 760,34 C990,14 1140,46 1280,36" stroke="url(#guideWaveGrad)" stroke-width="1.2" stroke-dasharray="2 7" fill="none" opacity="0.65"/>
</svg>
</div>""",
        unsafe_allow_html=True,
    )

    # 4. PREPARE YOUR ENVIRONMENT (7 cards)
    env_html = "".join(
        f'<div class="guide-env-card">'
        f'<div class="guide-mini-icon">{icon_svg}</div>'
        f'<div class="guide-mini-title">{title}</div>'
        f'<p class="guide-mini-desc">{desc}</p>'
        f'</div>'
        for icon_svg, title, desc in _GUIDE_ENV_CARDS
    )
    st.markdown(
        f"""<div class="pub-animate">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["env"]}</div><h2 class="guide-sec-title">Prepare Your <span>Environment</span></h2></div>
<p class="guide-sec-sub">Set up the right environment for a smooth and accurate interview experience.</p>
<div class="guide-env-grid">{env_html}</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 5. SELECT THE RIGHT INTERVIEW MODE & 6. MAKE EVERY ANSWER COUNT
    hr_bullets = _render_feat_bullets((
        "Practise behavioural questions.",
        "Answer communication-based questions.",
        "Focus on clarity and confidence.",
        "Review presentation-related feedback.",
    ))
    tech_bullets = _render_feat_bullets((
        "Select your technical domain.",
        "Choose skills and difficulty.",
        "Answer technical questions.",
        "Review concept-based evaluation.",
    ))
    answer_bullets = _render_feat_bullets((
        "Listen carefully to each question.",
        "Answer naturally and clearly.",
        "Keep your responses relevant to the question.",
        "Explain your technical concepts properly.",
        "Avoid unnecessary pauses and filler words.",
        "Maintain a comfortable posture.",
        "Take your time to think before answering.",
    ))
    comm_art = f'<div class="guide-box-art"><img src="{hr_art_url}" alt="Interview communication illustration"/></div>' if hr_art_url else ""

    st.markdown(
        f"""<div class="guide-two-col pub-animate">
<div class="guide-panel">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["mode"]}</div><h2 class="guide-sec-title">Select the Right <span>Interview Mode</span></h2></div>
<p class="guide-sec-sub">Choose the interview type based on your preparation goals.</p>
<div class="guide-mode-pair">
<div class="guide-mode-card">
<div class="guide-mode-head">{_FEAT_ICONS["hr"]}<h3 class="guide-mode-title">HR Mock Interview</h3></div>
<ul class="about-check-list">{hr_bullets}</ul>
</div>
<div class="guide-mode-card guide-mode-tech">
<div class="guide-mode-head">{_FEAT_ICONS["code"]}<h3 class="guide-mode-title">Technical Interview</h3></div>
<ul class="about-check-list">{tech_bullets}</ul>
</div>
</div>
</div>
<div class="guide-panel">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["play"]}</div><h2 class="guide-sec-title">Make Every Answer <span>Count</span></h2></div>
<p class="guide-sec-sub">Follow these guidelines while answering the interview questions.</p>
<div class="guide-glass-box">
<div class="feat-card-list-wrap"><ul class="about-check-list">{answer_bullets}</ul></div>
{comm_art}
</div>
</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 7. KNOW WHAT WE ANALYSE & 8. LEARN FROM YOUR PERFORMANCE
    table_rows = "".join(
        f'<tr><td><span class="guide-table-label">{icon_svg}<span>{label}</span></span></td><td>{desc}</td></tr>'
        for icon_svg, label, desc in _GUIDE_ANALYSIS_ROWS
    )
    perf_bullets = _render_feat_bullets((
        "Review your overall score.",
        "Read your detailed feedback.",
        "Understand your strengths.",
        "Identify areas that need improvement.",
        "Download your PDF report.",
        "Review individual question feedback.",
        "Use the Personal Progress Dashboard to compare attempts.",
    ))
    report_art = f'<div class="guide-box-art"><img src="{report_art_url}" alt="Performance report dashboard with download icon"/></div>' if report_art_url else ""

    st.markdown(
        f"""<div class="guide-two-col pub-animate">
<div class="guide-panel">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["chart"]}</div><h2 class="guide-sec-title">Know What We <span>Analyse</span></h2></div>
<p class="guide-sec-sub">Understand the different analysis and evaluation methods used in the platform.</p>
<div class="guide-table-wrap">
<table class="guide-table">
<thead><tr><th>Analysis</th><th>What We Analyse</th></tr></thead>
<tbody>{table_rows}</tbody>
</table>
</div>
</div>
<div class="guide-panel">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["perf"]}</div><h2 class="guide-sec-title">Learn From Your <span>Performance</span></h2></div>
<p class="guide-sec-sub">Use your results to identify strengths and continuously improve.</p>
<div class="guide-glass-box">
<div class="feat-card-list-wrap"><ul class="about-check-list">{perf_bullets}</ul></div>
{report_art}
</div>
</div>
</div>
<div class="guide-note-strip pub-animate">
<div class="guide-sec-icon">{_GUIDE_SEC_ICONS["info"]}</div>
<div><strong>Note:</strong> Performance indicators are intended to support interview practice and self-improvement. They should not be treated as psychological or medical assessments.</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 9. MAKE YOUR PRACTICE MORE EFFECTIVE (6 cards)
    tips_html = "".join(
        f'<div class="guide-tip-card">'
        f'<div class="guide-mini-icon">{icon_svg}</div>'
        f'<div class="guide-mini-title">{title}</div>'
        f'<p class="guide-mini-desc">{desc}</p>'
        f'</div>'
        for icon_svg, title, desc in _GUIDE_TIPS_CARDS
    )
    st.markdown(
        f"""<div class="pub-animate">
<div class="guide-sec-head"><div class="guide-sec-icon">{_GUIDE_SEC_ICONS["bulb"]}</div><h2 class="guide-sec-title">Make Your Practice <span>More Effective</span></h2></div>
<p class="guide-sec-sub">Follow these simple tips to get better results and improve consistently.</p>
<div class="guide-tips-grid">{tips_html}</div>
</div>""",
        unsafe_allow_html=True,
    )

    # 10. TECHNICAL REQUIREMENTS
    req_bullets = _render_feat_bullets((
        "A stable internet connection is required for live speech-to-text (audio analysis).",
        "Camera and microphone permissions are needed for video and audio analysis.",
    ))
    st.markdown(
        f"""<div class="guide-req-strip pub-animate">
<div class="guide-req-left">{_GUIDE_SEC_ICONS["laptop"]}<h3 class="guide-req-title">Technical Requirements</h3></div>
<div class="guide-req-list"><ul class="about-check-list">{req_bullets}</ul></div>
</div>""",
        unsafe_allow_html=True,
    )

    # 11. FINAL CALL-TO-ACTION
    with st.container(key="guide_cta_shell"):
        c_art, c_copy, c_btn = st.columns([0.85, 2.2, 1.15], vertical_alignment="center")
        with c_art:
            if target_url:
                st.markdown(
                    f'<div class="feat-cta-target"><img src="{target_url}" alt="Glowing target goal"/></div>',
                    unsafe_allow_html=True,
                )
        with c_copy:
            st.markdown(
                """<div class="feat-cta-copy">
<h3 class="feat-cta-title">You're Ready to Begin!</h3>
<p class="feat-cta-sub">Prepare. Practise. Improve. Succeed.</p>
</div>""",
                unsafe_allow_html=True,
            )
        with c_btn:
            with st.container(key="guide_cta_btn"):
                if st.button("Let's Get Started →", key="btn_pub_cta_guidelines", type="primary"):
                    _go_to_auth()


def render_public_landing_page() -> None:
    """Render the public website (Home, About, Features, Guidelines)."""
    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)
    active_tab = st.session_state.get("public_tab", "Home")
    if active_tab not in PUBLIC_TABS:
        active_tab = "Home"
        st.session_state.public_tab = "Home"

    _inject_public_css(active_tab)
    _render_public_header(active_tab)

    with st.container(key=f"pub_tab_view_{active_tab.lower()}"):
        if active_tab == "Home":
            _render_public_home()
        elif active_tab == "About":
            _render_public_about()
        elif active_tab == "Features":
            _render_public_features()
        elif active_tab == "Guidelines":
            _render_public_guidelines()
