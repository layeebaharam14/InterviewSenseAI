"""Personal Progress Dashboard UI (Phase 5 Redesign).

Data-driven personal interview analytics workspace layered over the preserved
InterviewSense AI background video (#bg-video). Every KPI, chart, attempt
comparison, insight, and history row is queried live from SQLite via the
existing Phase 4/5 services with strict authenticated-user ownership checks.
"""

from __future__ import annotations

import base64
import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import altair as alt
import pandas as pd
import streamlit as st

from src.interviewsense.auth import get_current_user, logout_user_session
from src.interviewsense.ui.profile_menu import render_profile_dropdown
from src.interviewsense.services.progress_dashboard import (
    _format_display_date,
    build_progress_dashboard_data,
    get_owned_interview_details,
)
from src.interviewsense.utils.styling import scroll_to_top

_BRAND_LOGO_SVG = """<svg width="26" height="26" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><circle cx="15" cy="17" r="11" stroke="#f43f5e" stroke-width="2.6"/><circle cx="15" cy="17" r="6.8" stroke="#f8fafc" stroke-width="2.2"/><circle cx="15" cy="17" r="2.8" fill="#38bdf8"/><path d="M16 16L26 6" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round"/><path d="M22.5 5.5L26 6L26.5 9.5" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>"""

_KPI_ICONS = (
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="5" y="4" width="14" height="17" rx="2" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.16)"/><path d="M9 4V2.5h6V4M9 12l2 2 4-4" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.6 0-7 1.3-7 3.8V19h9v-2c0-1.1.4-2.1 1-2.9-.7-.1-1.9-.1-3-.1Zm8 0c-.3 0-.6 0-1 .1 1.1.8 1.9 1.9 1.9 3.3V19H23v-2.2c0-2.5-4.4-3.8-7-3.8Z" fill="#38bdf8"/></svg>""",
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8.5 8L4 12l4.5 4M15.5 8L20 12l-4.5 4M13.5 5.5l-3 13" stroke="#7dd3fc" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#818cf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#a78bfa"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#c4b5fd"/></svg>""",
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M7 4h10v4a5 5 0 0 1-10 0V4Z" stroke="#facc15" stroke-width="2" fill="rgba(250,204,21,0.18)"/><path d="M7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3M12 13v4M8.5 20h7M10 17h4" stroke="#fde047" stroke-width="2" stroke-linecap="round"/></svg>""",
    """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="#22d3ee" stroke-width="2" fill="rgba(34,211,238,0.16)"/><path d="M3.5 9.5h17M8 3v4M16 3v4M12 13v4M10 15h4" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
)

_SEC_ICONS = {
    "trend": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 17l5-5 4 3 7-8M15.5 7H20v4.5" stroke="#22d3ee" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "bars": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="3.5" y="13" width="3.8" height="7.5" rx="1" fill="#38bdf8"/><rect x="10.1" y="9" width="3.8" height="11.5" rx="1" fill="#38bdf8"/><rect x="16.7" y="4.5" width="3.8" height="16" rx="1" fill="#7dd3fc"/></svg>""",
    "target": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="13" r="8" stroke="#38bdf8" stroke-width="2"/><circle cx="11" cy="13" r="4" stroke="#7dd3fc" stroke-width="1.8"/><path d="M12 12l7-7M16.5 5H19v2.5" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "bulb": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9.5 18h5M10 21h4M12 3.5a5.5 5.5 0 0 0-3.3 9.9c.5.4.8 1 .9 1.6h4.8c.1-.6.4-1.2.9-1.6A5.5 5.5 0 0 0 12 3.5Z" stroke="#7dd3fc" stroke-width="2" fill="rgba(56,189,248,0.16)"/></svg>""",
    "history": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><rect x="5" y="3.5" width="14" height="17" rx="2" stroke="#38bdf8" stroke-width="2" fill="rgba(56,189,248,0.14)"/><path d="M8.5 8.5h7M8.5 12h7M8.5 15.5h4.5" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round"/></svg>""",
    "check_cyan": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true" style="flex-shrink:0;margin-top:3px;"><circle cx="12" cy="12" r="10" fill="rgba(34,211,238,0.2)" stroke="#22d3ee" stroke-width="2"/><path d="M7.5 12.2l3 3 6-6.2" stroke="#7dd3fc" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "check_purple": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true" style="flex-shrink:0;margin-top:3px;"><circle cx="12" cy="12" r="10" fill="rgba(167,139,250,0.2)" stroke="#a78bfa" stroke-width="2"/><path d="M7.5 12.2l3 3 6-6.2" stroke="#ddd6fe" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "hr_badge": """<svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M16 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-8 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0 2c-2.6 0-7 1.3-7 3.8V19h9v-2c0-1.1.4-2.1 1-2.9-.7-.1-1.9-.1-3-.1Zm8 0c-.3 0-.6 0-1 .1 1.1.8 1.9 1.9 1.9 3.3V19H23v-2.2c0-2.5-4.4-3.8-7-3.8Z" fill="#c4b5fd"/></svg>""",
    "tech_badge": """<svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8.5 8L4 12l4.5 4M15.5 8L20 12l-4.5 4M13.5 5.5l-3 13" stroke="#7dd3fc" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
}


@st.cache_data
def _load_asset_url(filename: str) -> Optional[str]:
    """Load an image under assets/ as a base64 data URL (static asset only, never DB data)."""
    path = Path(__file__).resolve().parents[3] / "assets" / filename
    if not path.exists():
        return None
    try:
        return f"data:image/png;base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"
    except OSError:
        return None


def _fmt_score(value: Any, suffix: str = "/100") -> str:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return "N/A"
    rounded = round(float(value), 1)
    text = f"{int(rounded)}" if rounded.is_integer() else f"{rounded:.1f}"
    return f"{text}{suffix}"


def _fmt_short_date(iso_str: Optional[str]) -> str:
    if not iso_str:
        return "N/A"
    raw = str(iso_str).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%b %d, %Y")
        except ValueError:
            continue
    return raw


def _score_pill_class(value: Any) -> str:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return "pd-score-na"
    v = float(value)
    if v >= 75:
        return "pd-score-good"
    if v >= 55:
        return "pd-score-mid"
    return "pd-score-low"


def _compact_summary(summary: Optional[str], limit: int = 86) -> str:
    if not summary:
        return "Completed interview saved in history."
    txt = " ".join(str(summary).replace("|", " · ").split())
    if len(txt) > limit:
        txt = txt[: limit - 1].rstrip() + "…"
    return html.escape(txt)


def _inject_dashboard_css() -> None:
    raw_css = """
div[data-testid="stElementContainer"]:has(#progress-dashboard-marker),
div[data-testid="stElementContainer"]:has(#top-anchor) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
[data-testid="stHeaderActionElements"] {
    display: none !important;
}
#video-overlay {
    background: linear-gradient(180deg, rgba(2, 8, 24, 0.62) 0%, rgba(2, 8, 24, 0.72) 55%, rgba(2, 6, 20, 0.84) 100%) !important;
}
.block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 1280px !important;
    width: 100% !important;
    padding: 82px clamp(1rem, 2.8vw, 2.1rem) 2.6rem clamp(1rem, 2.8vw, 2.1rem) !important;
    margin: 0 auto !important;
    background: transparent !important;
    animation: none !important;
    box-sizing: border-box !important;
}
.st-key-pd_header_bar {
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    right: 0 !important;
    width: 100vw !important;
    height: 64px !important;
    z-index: 1000000 !important;
    background: rgba(3, 10, 28, 0.82) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border-bottom: 1px solid rgba(56, 189, 248, 0.24) !important;
    box-shadow: 0 6px 26px rgba(0, 0, 0, 0.36) !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 clamp(1rem, 2.8vw, 2.2rem) !important;
    box-sizing: border-box !important;
}
.st-key-pd_header_bar > div[data-testid="stVerticalBlock"],
.st-key-pd_header_bar div[data-testid="stHorizontalBlock"],
.st-key-pd_header_bar div[data-testid="stColumns"] {
    width: 100% !important;
    max-width: 1280px !important;
    height: 64px !important;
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
.st-key-pd_header_bar [data-testid="stColumn"],
.st-key-pd_header_bar [data-testid="stElementContainer"] {
    display: flex !important;
    align-items: center !important;
    padding: 0 !important;
    margin: 0 !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
}
.pd-brand {
    display: inline-flex;
    align-items: center;
    gap: 0.55rem;
    white-space: nowrap;
    font-size: 1.15rem;
    font-weight: 800;
    color: #f8fafc;
    line-height: 1;
}
.pd-brand-ai { color: #22d3ee; text-shadow: 0 0 14px rgba(34, 211, 238, 0.45); }
.st-key-pd_user_group {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: flex-end !important;
    gap: 0.7rem !important;
    width: auto !important;
    margin: 0 0 0 auto !important;
}
.st-key-pd_user_group > div[data-testid="stHorizontalBlock"],
.st-key-pd_user_group > div[data-testid="stVerticalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 0.7rem !important;
    width: auto !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}
.pd-user-profile {
    display: inline-flex;
    align-items: center;
    gap: 0.48rem;
    color: #e2e8f0;
    font-size: 0.88rem;
    font-weight: 600;
    white-space: nowrap;
    padding-right: 0.72rem;
    border-right: 1px solid rgba(56, 189, 248, 0.24);
}
.pd-user-icon {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.45);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #7dd3fc;
}
.st-key-pd_subnav div[data-testid="stHorizontalBlock"],
.st-key-pd_hero_row div[data-testid="stHorizontalBlock"],
.st-key-pd_charts_row div[data-testid="stHorizontalBlock"],
.st-key-pd_mid_row div[data-testid="stHorizontalBlock"],
.st-key-pd_hist_head div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}
.st-key-pd_subnav { margin-bottom: 0.4rem !important; }
.st-key-pd_subnav .stButton { margin: 0 !important; width: auto !important; }
.st-key-pd_back_btn button,
.st-key-pd_refresh_btn button {
    background: rgba(8, 22, 54, 0.72) !important;
    border: 1px solid rgba(56, 189, 248, 0.38) !important;
    border-radius: 999px !important;
    color: #e0f2fe !important;
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    min-height: 34px !important;
    height: 34px !important;
    padding: 0 1.05rem !important;
    width: auto !important;
    white-space: nowrap !important;
    transition: all 0.2s ease !important;
}
.st-key-pd_back_btn button:hover,
.st-key-pd_refresh_btn button:hover {
    border-color: #22d3ee !important;
    background: rgba(14, 116, 144, 0.28) !important;
    color: #ffffff !important;
}
.st-key-pd_new_btn { display: flex !important; justify-content: flex-end !important; width: 100% !important; }
.st-key-pd_new_btn .stButton { width: auto !important; margin: 0 0 0 auto !important; display: flex !important; justify-content: flex-end !important; }
.st-key-pd_new_btn button {
    background: linear-gradient(110deg, #2563EB 0%, #06B6D4 100%) !important;
    border: none !important;
    border-radius: 999px !important;
    color: #ffffff !important;
    font-size: 0.84rem !important;
    font-weight: 700 !important;
    text-transform: none !important;
    min-height: 36px !important;
    height: 36px !important;
    padding: 0 1.25rem !important;
    width: auto !important;
    white-space: nowrap !important;
    box-shadow: 0 6px 20px rgba(6, 182, 212, 0.34) !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}
.st-key-pd_new_btn button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 8px 26px rgba(6, 182, 212, 0.5) !important;
}
.st-key-pd_hero_row { margin: 0.25rem 0 1.05rem 0 !important; }
.pd-hero-title {
    font-size: clamp(1.85rem, 3.2vw, 2.55rem) !important;
    font-weight: 800 !important;
    color: #ffffff !important;
    text-align: left !important;
    margin: 0 0 0.32rem 0 !important;
    line-height: 1.14 !important;
    letter-spacing: -0.02em !important;
    text-shadow: 0 2px 14px rgba(0, 0, 0, 0.45) !important;
}
.pd-hero-title > span[id] { color: #ffffff !important; text-shadow: none !important; }
.pd-hero-title > span[id] > span { color: #22d3ee !important; text-shadow: 0 0 22px rgba(34, 211, 238, 0.45) !important; }
.pd-hero-sub {
    color: #cbd5e1 !important;
    font-size: 0.96rem !important;
    margin: 0 !important;
    text-align: left !important;
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.5) !important;
}
.pd-hero-art { display: flex; justify-content: flex-end; align-items: center; }
.pd-hero-art img {
    width: 196px;
    max-width: 100%;
    height: auto;
    display: block;
    mix-blend-mode: screen;
    filter: drop-shadow(0 0 16px rgba(56, 189, 248, 0.35));
}
.pd-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 0.85rem;
    margin-bottom: 1.15rem;
}
.pd-kpi-card {
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.84) 0%, rgba(5, 16, 40, 0.86) 100%);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(56, 189, 248, 0.36);
    border-radius: 15px;
    padding: 0.95rem 0.95rem;
    display: flex;
    align-items: center;
    gap: 0.72rem;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(125, 211, 252, 0.14);
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
    text-align: left;
}
.pd-kpi-card:hover {
    transform: translateY(-3px);
    border-color: rgba(34, 211, 238, 0.82);
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.24);
}
.pd-kpi-icon {
    width: 40px;
    height: 40px;
    border-radius: 11px;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.32);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.pd-kpi-val {
    color: #ffffff;
    font-size: 1.38rem;
    font-weight: 800;
    line-height: 1.15;
    white-space: nowrap;
}
.pd-kpi-val-date { font-size: 1.02rem; }
.pd-kpi-lbl {
    color: #cbd5e1;
    font-size: 0.76rem;
    font-weight: 500;
    line-height: 1.28;
    margin-top: 2px;
}
.st-key-pd_graph_toolbar {
    margin: 0 0 1.15rem 0 !important;
}
.st-key-pd_graph_toolbar div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    gap: 0.95rem !important;
    align-items: center !important;
}
.st-key-pd_graph_toolbar [data-testid="stColumn"] {
    padding: 0 !important;
    background: transparent !important;
    border: none !important;
}
.st-key-pd_graph_toolbar .stButton {
    margin: 0 !important;
    width: 100% !important;
}
.st-key-pd_btn_over_wrap button,
.st-key-pd_btn_comp_wrap button {
    min-height: 64px !important;
    height: 64px !important;
    width: 100% !important;
    max-width: none !important;
    border-radius: 16px !important;
    font-size: 1.04rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.015em !important;
    text-transform: none !important;
    color: #f8fafc !important;
    backdrop-filter: blur(16px) !important;
    -webkit-backdrop-filter: blur(16px) !important;
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease, background 0.22s ease !important;
}
.st-key-pd_btn_over_wrap button {
    background: linear-gradient(135deg, rgba(10, 32, 74, 0.84) 0%, rgba(5, 18, 44, 0.88) 100%) !important;
    border: 1px solid rgba(34, 211, 238, 0.44) !important;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38), 0 0 16px rgba(6, 182, 212, 0.14), inset 0 1px 0 rgba(186, 230, 253, 0.16) !important;
}
.st-key-pd_btn_over_wrap button:hover {
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.86) !important;
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.46), 0 0 26px rgba(6, 182, 212, 0.3) !important;
}
.st-key-pd_btn_over_active button {
    background: linear-gradient(115deg, rgba(14, 116, 144, 0.92) 0%, rgba(37, 99, 235, 0.92) 100%) !important;
    border: 1.5px solid #22d3ee !important;
    box-shadow: 0 12px 32px rgba(6, 182, 212, 0.42), 0 0 24px rgba(34, 211, 238, 0.35) !important;
}
.st-key-pd_btn_comp_wrap button {
    background: linear-gradient(135deg, rgba(24, 22, 72, 0.84) 0%, rgba(7, 16, 44, 0.88) 100%) !important;
    border: 1px solid rgba(167, 139, 250, 0.46) !important;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38), 0 0 16px rgba(139, 92, 246, 0.14), inset 0 1px 0 rgba(221, 214, 254, 0.16) !important;
}
.st-key-pd_btn_comp_wrap button:hover {
    transform: translateY(-2px) !important;
    border-color: rgba(196, 181, 253, 0.9) !important;
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.46), 0 0 26px rgba(139, 92, 246, 0.3) !important;
}
.st-key-pd_btn_comp_active button {
    background: linear-gradient(115deg, rgba(109, 40, 217, 0.92) 0%, rgba(14, 165, 233, 0.92) 100%) !important;
    border: 1.5px solid #c4b5fd !important;
    box-shadow: 0 12px 32px rgba(139, 92, 246, 0.42), 0 0 24px rgba(167, 139, 250, 0.35) !important;
}
.st-key-pd_refresh_tb_wrap button {
    min-height: 64px !important;
    height: 64px !important;
    width: 100% !important;
    border-radius: 16px !important;
    background: rgba(8, 24, 56, 0.8) !important;
    border: 1px solid rgba(56, 189, 248, 0.44) !important;
    color: #e0f2fe !important;
    font-size: 0.95rem !important;
    font-weight: 700 !important;
    text-transform: none !important;
    white-space: nowrap !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.36) !important;
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease, background 0.22s ease !important;
}
.st-key-pd_refresh_tb_wrap button:hover {
    transform: translateY(-2px) !important;
    background: rgba(14, 116, 144, 0.32) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    box-shadow: 0 12px 30px rgba(6, 182, 212, 0.28) !important;
}
.st-key-pd_active_chart_card {
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.88) 0%, rgba(5, 16, 40, 0.9) 100%) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(34, 211, 238, 0.48) !important;
    border-radius: 18px !important;
    padding: 1.35rem 1.5rem 1.25rem 1.5rem !important;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.44), 0 0 28px rgba(6, 182, 212, 0.16), inset 0 1px 0 rgba(186, 230, 253, 0.16) !important;
    margin-bottom: 1.15rem !important;
}
.st-key-pd_active_chart_head div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}
.st-key-pd_close_chart_wrap {
    display: flex !important;
    justify-content: flex-end !important;
    width: 100% !important;
}
.st-key-pd_close_chart_wrap .stButton { width: auto !important; margin: 0 0 0 auto !important; }
.st-key-pd_close_chart_wrap button {
    background: rgba(15, 23, 42, 0.72) !important;
    border: 1px solid rgba(148, 163, 184, 0.4) !important;
    border-radius: 999px !important;
    color: #cbd5e1 !important;
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    min-height: 32px !important;
    height: 32px !important;
    padding: 0 0.9rem !important;
    width: auto !important;
    white-space: nowrap !important;
}
.st-key-pd_close_chart_wrap button:hover {
    border-color: #22d3ee !important;
    color: #ffffff !important;
}
.st-key-pd_toggle_hist_wrap {
    display: flex !important;
    justify-content: flex-end !important;
    width: 100% !important;
}
.st-key-pd_toggle_hist_wrap .stButton { width: auto !important; margin: 0 0 0 auto !important; }
.st-key-pd_toggle_hist_wrap button {
    background: rgba(8, 24, 56, 0.78) !important;
    border: 1px solid rgba(56, 189, 248, 0.46) !important;
    border-radius: 999px !important;
    color: #e0f2fe !important;
    font-size: 0.85rem !important;
    font-weight: 700 !important;
    min-height: 36px !important;
    height: 36px !important;
    padding: 0 1.2rem !important;
    width: auto !important;
    white-space: nowrap !important;
    transition: all 0.2s ease !important;
}
.st-key-pd_toggle_hist_wrap button:hover {
    background: rgba(14, 116, 144, 0.32) !important;
    border-color: #22d3ee !important;
    color: #ffffff !important;
    box-shadow: 0 0 16px rgba(34, 211, 238, 0.26) !important;
}
.pd-hist-scroll {
    max-height: 460px;
    overflow-y: auto;
    border-radius: 12px;
    border: 1px solid rgba(56, 189, 248, 0.16);
}
.st-key-pd_charts_row,
.st-key-pd_mid_row {
    margin-bottom: 1.1rem !important;
}
.st-key-pd_charts_row > div[data-testid="stHorizontalBlock"],
.st-key-pd_mid_row > div[data-testid="stHorizontalBlock"] {
    gap: 1.1rem !important;
    align-items: stretch !important;
}
.st-key-pd_charts_row [data-testid="stColumn"],
.st-key-pd_mid_row [data-testid="stColumn"] {
    display: flex !important;
    flex-direction: column !important;
    align-items: stretch !important;
}
.st-key-pd_charts_row [data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
.st-key-pd_mid_row [data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
}
.st-key-pd_chart_left,
.st-key-pd_chart_right,
.st-key-pd_improve_card,
.st-key-pd_insights_card,
.st-key-pd_history_card {
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.84) 0%, rgba(5, 16, 40, 0.86) 100%) !important;
    backdrop-filter: blur(18px) !important;
    -webkit-backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(56, 189, 248, 0.36) !important;
    border-radius: 18px !important;
    padding: 1.25rem 1.35rem 1.15rem 1.35rem !important;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(125, 211, 252, 0.14) !important;
    flex: 1 1 auto !important;
    height: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
    transition: transform 0.24s ease, border-color 0.24s ease, box-shadow 0.24s ease !important;
}
.st-key-pd_history_card [data-testid="stSelectbox"] label,
.st-key-pd_history_card [data-testid="stSelectbox"] label p {
    color: #cbd5e1 !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
}
.st-key-pd_chart_left:hover,
.st-key-pd_chart_right:hover,
.st-key-pd_improve_card:hover,
.st-key-pd_insights_card:hover {
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.72) !important;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.48), 0 0 24px rgba(6, 182, 212, 0.18) !important;
}
.pd-box-head {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin: 0 0 0.2rem 0;
}
.pd-box-title {
    color: #ffffff;
    font-size: 1.16rem;
    font-weight: 800;
    margin: 0;
    text-align: left;
}
.pd-box-sub {
    color: #94a3b8 !important;
    font-size: 0.84rem !important;
    margin: 0 0 0.75rem 0 !important;
    text-align: left !important;
}
.pd-comp-counts {
    display: flex;
    gap: 0.8rem;
    margin-top: 0.55rem;
}
.pd-comp-pill {
    flex: 1 1 0;
    background: rgba(14, 34, 78, 0.68);
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 12px;
    padding: 0.55rem 0.85rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 0.84rem;
    color: #cbd5e1;
}
.pd-comp-pill strong { color: #ffffff; font-size: 1.08rem; }
.pd-journey-pair {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    gap: 0.85rem;
    align-items: center;
    margin: 0.5rem 0 0.95rem 0;
}
.pd-attempt-box {
    border-radius: 14px;
    padding: 1.1rem 1rem;
    text-align: center;
    border: 1px solid rgba(56, 189, 248, 0.45);
    background: linear-gradient(155deg, rgba(16, 48, 96, 0.62) 0%, rgba(7, 22, 54, 0.76) 100%);
    box-shadow: inset 0 1px 0 rgba(186, 230, 253, 0.14);
}
.pd-attempt-latest {
    border-color: rgba(52, 211, 153, 0.58);
    background: linear-gradient(155deg, rgba(16, 62, 68, 0.6) 0%, rgba(6, 24, 42, 0.78) 100%);
}
.pd-attempt-decline {
    border-color: rgba(248, 113, 113, 0.58);
    background: linear-gradient(155deg, rgba(78, 22, 34, 0.6) 0%, rgba(28, 14, 34, 0.78) 100%);
}
.pd-attempt-lbl { color: #cbd5e1; font-size: 0.84rem; font-weight: 600; margin-bottom: 0.25rem; }
.pd-attempt-val { color: #ffffff; font-size: 1.95rem; font-weight: 800; line-height: 1.15; }
.pd-val-pos { color: #4ade80; }
.pd-val-neg { color: #fca5a5; }
.pd-val-flat { color: #fde047; }
.pd-journey-arrow { color: #38bdf8; font-size: 1.65rem; font-weight: 800; }
.pd-journey-stats {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.7rem;
}
.pd-js-tile {
    background: rgba(8, 22, 54, 0.72);
    border: 1px solid rgba(56, 189, 248, 0.28);
    border-radius: 12px;
    padding: 0.7rem 0.8rem;
    text-align: center;
}
.pd-js-val { color: #ffffff; font-size: 1.05rem; font-weight: 800; }
.pd-js-lbl { color: #94a3b8; font-size: 0.74rem; margin-top: 2px; }
.st-key-pd_insight_tabs_row {
    margin: 0.45rem 0 0.78rem 0 !important;
}
.st-key-pd_insight_tabs_row div[data-testid="stHorizontalBlock"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    gap: 0.78rem !important;
    align-items: stretch !important;
}
.st-key-pd_insight_tabs_row [data-testid="stColumn"] {
    padding: 0 !important;
    background: transparent !important;
    border: none !important;
}
.st-key-pd_insight_tabs_row .stButton {
    margin: 0 !important;
    width: 100% !important;
}
.st-key-pd_ins_obs_wrap button,
.st-key-pd_ins_rec_wrap button {
    min-height: 54px !important;
    height: 54px !important;
    width: 100% !important;
    max-width: none !important;
    border-radius: 14px !important;
    font-size: 0.96rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.01em !important;
    text-transform: none !important;
    color: #e2e8f0 !important;
    backdrop-filter: blur(14px) !important;
    -webkit-backdrop-filter: blur(14px) !important;
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, color 0.2s ease !important;
}
.st-key-pd_ins_obs_wrap button {
    background: linear-gradient(135deg, rgba(10, 32, 74, 0.76) 0%, rgba(5, 18, 44, 0.84) 100%) !important;
    border: 1px solid rgba(34, 211, 238, 0.36) !important;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(186, 230, 253, 0.14) !important;
}
.st-key-pd_ins_obs_wrap button:hover {
    transform: translateY(-2px) !important;
    border-color: rgba(34, 211, 238, 0.82) !important;
    color: #ffffff !important;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.44), 0 0 22px rgba(6, 182, 212, 0.28) !important;
}
.st-key-pd_ins_obs_active button {
    background: linear-gradient(115deg, rgba(14, 116, 144, 0.94) 0%, rgba(37, 99, 235, 0.92) 100%) !important;
    border: 1.5px solid #22d3ee !important;
    color: #ffffff !important;
    box-shadow: 0 10px 28px rgba(6, 182, 212, 0.38), 0 0 20px rgba(34, 211, 238, 0.3), inset 0 1px 0 rgba(224, 242, 254, 0.28) !important;
}
.st-key-pd_ins_rec_wrap button {
    background: linear-gradient(135deg, rgba(28, 22, 74, 0.76) 0%, rgba(10, 16, 44, 0.84) 100%) !important;
    border: 1px solid rgba(167, 139, 250, 0.38) !important;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(221, 214, 254, 0.14) !important;
}
.st-key-pd_ins_rec_wrap button:hover {
    transform: translateY(-2px) !important;
    border-color: rgba(196, 181, 253, 0.86) !important;
    color: #ffffff !important;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.44), 0 0 22px rgba(139, 92, 246, 0.28) !important;
}
.st-key-pd_ins_rec_active button {
    background: linear-gradient(115deg, rgba(109, 40, 217, 0.92) 0%, rgba(14, 165, 233, 0.88) 100%) !important;
    border: 1.5px solid #c4b5fd !important;
    color: #ffffff !important;
    box-shadow: 0 10px 28px rgba(139, 92, 246, 0.38), 0 0 20px rgba(167, 139, 250, 0.3), inset 0 1px 0 rgba(237, 233, 254, 0.28) !important;
}
@keyframes pdInsightPanelIn {
    from { opacity: 0; transform: translateY(5px); }
    to { opacity: 1; transform: translateY(0); }
}
.pd-insight-panel {
    width: 100%;
    border-radius: 15px;
    padding: 1.1rem 1.2rem;
    text-align: left;
    box-sizing: border-box;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    animation: pdInsightPanelIn 0.2s ease-out;
}
.pd-insight-panel-obs {
    background: linear-gradient(155deg, rgba(8, 28, 66, 0.82) 0%, rgba(5, 16, 40, 0.88) 100%);
    border: 1px solid rgba(56, 189, 248, 0.38);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(125, 211, 252, 0.14);
}
.pd-insight-panel-rec {
    background: linear-gradient(155deg, rgba(28, 20, 68, 0.8) 0%, rgba(10, 14, 42, 0.88) 100%);
    border: 1px solid rgba(167, 139, 250, 0.42);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(221, 214, 254, 0.14);
}
.pd-insight-panel-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.65rem;
    margin: 0 0 0.78rem 0;
    padding-bottom: 0.55rem;
    border-bottom: 1px solid rgba(56, 189, 248, 0.18);
}
.pd-insight-panel-rec .pd-insight-panel-head {
    border-bottom-color: rgba(167, 139, 250, 0.2);
}
.pd-insight-panel-title {
    color: #38bdf8;
    font-size: 0.98rem;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
}
.pd-insight-panel-rec .pd-insight-panel-title {
    color: #c4b5fd;
}
.pd-insight-count {
    font-size: 0.74rem;
    font-weight: 700;
    color: #7dd3fc;
    background: rgba(14, 165, 233, 0.16);
    border: 1px solid rgba(56, 189, 248, 0.34);
    border-radius: 999px;
    padding: 0.14rem 0.62rem;
    white-space: nowrap;
}
.pd-insight-panel-rec .pd-insight-count {
    color: #ddd6fe;
    background: rgba(139, 92, 246, 0.18);
    border-color: rgba(167, 139, 250, 0.38);
}
.pd-insight-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.62rem;
}
.pd-insight-list li {
    display: flex;
    align-items: flex-start;
    gap: 0.65rem;
    color: #e8f1fb;
    font-size: 0.91rem;
    line-height: 1.54;
    background: rgba(12, 32, 68, 0.56);
    border: 1px solid rgba(56, 189, 248, 0.18);
    border-radius: 11px;
    padding: 0.7rem 0.9rem;
    overflow-wrap: break-word;
    word-break: break-word;
}
.pd-insight-panel-rec .pd-insight-list li {
    background: rgba(34, 24, 78, 0.5);
    border-color: rgba(167, 139, 250, 0.22);
}
.pd-insight-list li svg {
    flex-shrink: 0;
    margin-top: 2px;
}
@media (prefers-reduced-motion: reduce) {
    .pd-insight-panel { animation: none; }
}
.pd-hist-table {
    width: 100%;
    border-collapse: collapse;
    margin: 0.35rem 0 0.85rem 0;
    border-radius: 12px;
    overflow: hidden;
}
.pd-hist-table th {
    background: rgba(14, 42, 88, 0.58);
    color: #cbd5e1;
    font-size: 0.82rem;
    font-weight: 700;
    text-align: left;
    padding: 0.72rem 0.85rem;
    border-bottom: 1px solid rgba(56, 189, 248, 0.3);
}
.pd-hist-table td {
    padding: 0.72rem 0.85rem;
    color: #dce7f5;
    font-size: 0.86rem;
    border-bottom: 1px solid rgba(56, 189, 248, 0.14);
    vertical-align: middle;
    text-align: left;
}
.pd-hist-table tbody tr:hover { background: rgba(56, 189, 248, 0.08); }
.pd-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    padding: 0.22rem 0.65rem;
    border-radius: 999px;
    font-size: 0.77rem;
    font-weight: 700;
    white-space: nowrap;
}
.pd-badge-hr {
    background: rgba(99, 102, 241, 0.22);
    border: 1px solid rgba(167, 139, 250, 0.52);
    color: #ddd6fe;
}
.pd-badge-tech {
    background: rgba(14, 165, 233, 0.2);
    border: 1px solid rgba(56, 189, 248, 0.52);
    color: #7dd3fc;
}
.pd-score-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 56px;
    padding: 0.2rem 0.58rem;
    border-radius: 8px;
    font-size: 0.82rem;
    font-weight: 800;
}
.pd-score-good { background: rgba(34, 197, 94, 0.22); border: 1px solid rgba(74, 222, 128, 0.5); color: #86efac; }
.pd-score-mid { background: rgba(234, 179, 8, 0.2); border: 1px solid rgba(250, 204, 21, 0.45); color: #fde047; }
.pd-score-low { background: rgba(239, 68, 68, 0.2); border: 1px solid rgba(248, 113, 113, 0.5); color: #fca5a5; }
.pd-score-na { background: rgba(148, 163, 184, 0.16); border: 1px solid rgba(148, 163, 184, 0.35); color: #cbd5e1; }
.pd-empty-panel {
    background: linear-gradient(155deg, rgba(10, 26, 62, 0.86) 0%, rgba(5, 16, 40, 0.88) 100%);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(56, 189, 248, 0.38);
    border-radius: 20px;
    padding: 2.3rem 2rem;
    text-align: center;
    max-width: 680px;
    margin: 1.5rem auto 1rem auto;
    box-shadow: 0 16px 42px rgba(0, 0, 0, 0.44);
}
.pd-ach-banner {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.4rem;
    background: linear-gradient(120deg, rgba(12, 34, 78, 0.84) 0%, rgba(8, 22, 54, 0.86) 55%, rgba(28, 24, 76, 0.8) 100%);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(56, 189, 248, 0.46);
    border-radius: 20px;
    padding: 1.35rem 2rem;
    margin-top: 1.15rem;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42), 0 0 28px rgba(6, 182, 212, 0.16);
}
.pd-ach-art {
    padding-right: 1.4rem;
    border-right: 1px solid rgba(56, 189, 248, 0.28);
    display: flex;
    align-items: center;
}
.pd-ach-art img {
    width: 112px;
    height: auto;
    display: block;
    mix-blend-mode: screen;
    filter: drop-shadow(0 0 16px rgba(34, 211, 238, 0.45));
}
.pd-ach-title {
    color: #ffffff;
    font-size: clamp(1.3rem, 2.2vw, 1.7rem);
    font-weight: 800;
    margin: 0 0 0.2rem 0;
    text-align: left;
}
.pd-ach-sub { color: #d6e2f0 !important; font-size: 0.96rem !important; margin: 0 !important; text-align: left !important; }
@media (max-width: 1120px) {
    .pd-kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 780px) {
    .pd-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .pd-insights-pair, .pd-journey-stats { grid-template-columns: 1fr; }
    .pd-ach-banner { flex-direction: column; text-align: center; }
    .pd-ach-art { border-right: none; padding-right: 0; }
    .pd-ach-title, .pd-ach-sub { text-align: center !important; }
}
@media (max-width: 540px) {
    .pd-kpi-grid { grid-template-columns: 1fr; }
    .pd-brand-text { display: none; }
}
@media (prefers-reduced-motion: reduce) {
    .pd-kpi-card, .st-key-pd_chart_left, .st-key-pd_chart_right, .st-key-pd_improve_card, .st-key-pd_insights_card {
        transition: none !important;
        transform: none !important;
    }
}
"""
    compact_css = "\n".join(line.strip() for line in raw_css.splitlines() if line.strip())
    st.markdown(f'<style>\n{compact_css}\n</style>\n<div id="progress-dashboard-marker"></div>', unsafe_allow_html=True)


def _render_private_header(display_name: str) -> None:
    with st.container(key="pd_header_bar"):
        col_brand, col_user = st.columns([5.5, 4.5], vertical_alignment="center")
        with col_brand:
            st.markdown(
                f'<div class="pd-brand">{_BRAND_LOGO_SVG}'
                '<span class="pd-brand-text">InterviewSense <span class="pd-brand-ai">AI</span></span></div>',
                unsafe_allow_html=True,
            )
        with col_user:
            with st.container(key="pd_user_group"):
                render_profile_dropdown()


def _render_performance_line_chart(combined_rows: list[dict[str, Any]]) -> None:
    if not combined_rows:
        st.info("Complete at least one scored interview to plot your performance trend.")
        return

    df = pd.DataFrame(combined_rows)
    series_order = ["Overall", "HR", "Technical"]
    present = [s for s in series_order if s in set(df["series"])]
    color_map = {"Overall": "#22d3ee", "HR": "#a78bfa", "Technical": "#3b82f6"}

    chart = (
        alt.Chart(df)
        .mark_line(strokeWidth=2.6, point=alt.OverlayMarkDef(size=85, filled=True))
        .encode(
            x=alt.X(
                "attempt:O",
                title="Chronological Attempt #",
                axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", labelAngle=0),
            ),
            y=alt.Y(
                "total_score:Q",
                title="Score (%)",
                scale=alt.Scale(domain=[0, 100]),
                axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)"),
            ),
            color=alt.Color(
                "series:N",
                scale=alt.Scale(domain=present, range=[color_map[s] for s in present]),
                legend=alt.Legend(orient="bottom", title=None, labelColor="#e2e8f0"),
            ),
            tooltip=[
                alt.Tooltip("series:N", title="Series"),
                alt.Tooltip("attempt:O", title="Attempt #"),
                alt.Tooltip("display_date:N", title="Date"),
                alt.Tooltip("interview_type:N", title="Type"),
                alt.Tooltip("total_score:Q", title="Score (/100)", format=".1f"),
            ],
        )
        .properties(height=340)
        .configure_view(strokeWidth=0, fill="rgba(4, 14, 34, 0.48)")
        .configure(background="transparent")
    )
    st.altair_chart(chart, width="stretch")


def _render_type_comparison_chart(type_comp: dict[str, Any], comp_rows: list[dict[str, Any]]) -> None:
    hr_cnt = type_comp["HR"]["count"]
    tech_cnt = type_comp["Technical"]["count"]

    if not type_comp["can_compare"]:
        st.info(
            "Complete at least one scored HR interview and one scored Technical interview "
            "to unlock the side-by-side HR vs Technical comparison chart."
        )
    else:
        df = pd.DataFrame(comp_rows)
        chart = (
            alt.Chart(df)
            .mark_bar(cornerRadiusTopLeft=7, cornerRadiusTopRight=7)
            .encode(
                x=alt.X("metric:N", title=None, axis=alt.Axis(labelColor="#e2e8f0", labelAngle=0)),
                y=alt.Y(
                    "score:Q",
                    title="Score (%)",
                    scale=alt.Scale(domain=[0, 100]),
                    axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)"),
                ),
                xOffset="interview_type:N",
                color=alt.Color(
                    "interview_type:N",
                    scale=alt.Scale(domain=["HR", "Technical"], range=["#22d3ee", "#a78bfa"]),
                    legend=alt.Legend(orient="bottom", title=None, labelColor="#e2e8f0"),
                ),
                tooltip=[
                    alt.Tooltip("interview_type:N", title="Type"),
                    alt.Tooltip("metric:N", title="Metric"),
                    alt.Tooltip("score:Q", title="Score (/100)", format=".1f"),
                ],
            )
            .properties(height=310)
            .configure_view(strokeWidth=0, fill="rgba(4, 14, 34, 0.48)")
            .configure(background="transparent")
        )
        st.altair_chart(chart, width="stretch")

    st.markdown(
        f"""<div class="pd-comp-counts">
<div class="pd-comp-pill"><span>HR Interviews</span><strong>{hr_cnt}</strong></div>
<div class="pd-comp-pill"><span>Technical Interviews</span><strong>{tech_cnt}</strong></div>
</div>""",
        unsafe_allow_html=True,
    )


def render_progress_dashboard_page() -> None:
    """Render the Personal Progress Dashboard for the currently logged-in user."""
    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)
    _inject_dashboard_css()

    user = get_current_user()
    if user is None:
        st.session_state.current_page = "login"
        st.rerun()
        return

    display_name = html.escape(str(user.get("name") or user.get("email") or "Candidate"))
    _render_private_header(display_name)

    # Sub-header controls: Back to Home + New Interview
    with st.container(key="pd_subnav"):
        c_back, _, c_new = st.columns([1.6, 5.2, 1.8], vertical_alignment="center")
        with c_back:
            with st.container(key="pd_back_btn"):
                if st.button("← Back to Home", key="pd_back_home", type="secondary"):
                    st.session_state.current_page = "landing"
                    st.session_state.current_tab = "Home"
                    scroll_to_top()
                    st.rerun()
                    return
        with c_new:
            with st.container(key="pd_new_btn"):
                if st.button("New Interview →", key="pd_start_interview", type="primary"):
                    st.session_state.current_page = "mode_selection"
                    scroll_to_top()
                    st.rerun()
                    return

    # Compact hero intro
    dash_robot_url = _load_asset_url("dash_robot.png")
    trophy_url = _load_asset_url("dash_trophy.png")
    with st.container(key="pd_hero_row"):
        c_title, c_art = st.columns([3.6, 1.2], vertical_alignment="center")
        with c_title:
            st.markdown(
                """<h1 class="pd-hero-title">Your Personal <span>Progress Dashboard</span></h1>
<p class="pd-hero-sub">Track your journey, understand your performance, and discover opportunities to improve.</p>""",
                unsafe_allow_html=True,
            )
        with c_art:
            if dash_robot_url:
                st.markdown(
                    f'<div class="pd-hero-art"><img src="{dash_robot_url}" alt="Analytics assistant robot"/></div>',
                    unsafe_allow_html=True,
                )

    # ALWAYS query SQLite live (zero caching) so new completed interviews appear immediately
    data = build_progress_dashboard_data()

    # Friendly empty state
    if not data["has_history"]:
        st.markdown(
            """<div class="pd-empty-panel">
<h2 style="color:#ffffff;margin:0 0 0.5rem 0;font-size:1.55rem;">Your progress journey starts here</h2>
<p style="color:#cbd5e1;font-size:0.96rem;line-height:1.6;margin:0 auto;max-width:540px;">Complete your first HR Mock Interview or Technical Interview to unlock live statistics, score trend charts, improvement comparisons, and personalised insights.</p>
</div>""",
            unsafe_allow_html=True,
        )
        _, c_mid, _ = st.columns([1.4, 1.4, 1.4])
        with c_mid:
            if st.button("Start Your First Interview", key="pd_empty_start", type="primary", width="stretch"):
                st.session_state.current_page = "mode_selection"
                scroll_to_top()
                st.rerun()
        return

    stats = data["overall_stats"]
    type_comp = data["type_comparison"]
    comps = data["attempt_comparisons"]
    charts = data["chart_data"]
    themes = data["feedback_themes"]
    insights = data["insights"]
    sessions_desc = data["sessions_desc"]

    # -----------------------------------------------------------------
    # 5. OVERALL PERFORMANCE STATISTICS (6 KPI glassmorphism cards)
    # -----------------------------------------------------------------
    kpi_items = (
        (str(stats["total_completed"]), "Completed Interviews", _KPI_ICONS[0], ""),
        (str(stats["hr_count"]), "HR Interviews", _KPI_ICONS[1], ""),
        (str(stats["technical_count"]), "Technical Interviews", _KPI_ICONS[2], ""),
        (_fmt_score(stats["average_score"], "%"), "Average Score", _KPI_ICONS[3], ""),
        (_fmt_score(stats["best_score"], "%"), "Best Score", _KPI_ICONS[4], ""),
        (_fmt_short_date(stats.get("latest_date")), "Latest Interview", _KPI_ICONS[5], " pd-kpi-val-date"),
    )
    kpi_html = "".join(
        f'<div class="pd-kpi-card"><div class="pd-kpi-icon">{icon}</div>'
        f'<div><div class="pd-kpi-val{cls}">{html.escape(val)}</div><div class="pd-kpi-lbl">{lbl}</div></div></div>'
        for val, lbl, icon, cls in kpi_items
    )
    st.markdown(f'<div class="pd-kpi-grid">{kpi_html}</div>', unsafe_allow_html=True)

    # -----------------------------------------------------------------
    # 6. GRAPH SELECTION TOOLBAR (HIDDEN BY DEFAULT) + REFRESH DATA
    # -----------------------------------------------------------------
    if "pd_active_graph" not in st.session_state:
        st.session_state["pd_active_graph"] = None
    active_graph = st.session_state["pd_active_graph"]

    with st.container(key="pd_graph_toolbar"):
        col_g1, col_g2, col_ref = st.columns([2.35, 2.35, 1.15], vertical_alignment="center")
        with col_g1:
            over_cls = "pd_btn_over_active" if active_graph == "over_time" else "pd_btn_over_idle"
            with st.container(key="pd_btn_over_wrap"):
                with st.container(key=over_cls):
                    if st.button("📈  Performance Over Time", key="pd_btn_graph_over_time", type="secondary", width="stretch"):
                        st.session_state["pd_active_graph"] = None if active_graph == "over_time" else "over_time"
                        st.rerun()
                        return
        with col_g2:
            comp_cls = "pd_btn_comp_active" if active_graph == "comparison" else "pd_btn_comp_idle"
            with st.container(key="pd_btn_comp_wrap"):
                with st.container(key=comp_cls):
                    if st.button("📊  HR vs Technical Performance", key="pd_btn_graph_comparison", type="secondary", width="stretch"):
                        st.session_state["pd_active_graph"] = None if active_graph == "comparison" else "comparison"
                        st.rerun()
                        return
        with col_ref:
            with st.container(key="pd_refresh_tb_wrap"):
                if st.button("Refresh Data ↻", key="pd_refresh_data", type="secondary", width="stretch"):
                    with st.spinner("Refreshing dashboard data..."):
                        st.session_state["_pd_last_refresh_ts"] = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
                    st.rerun()
                    return

    # Dedicated single-graph container — renders ONLY the selected graph (never both!)
    if active_graph == "over_time":
        with st.container(key="pd_active_chart_card"):
            with st.container(key="pd_active_chart_head"):
                ch_l, ch_r = st.columns([5.0, 1.2], vertical_alignment="center")
                with ch_l:
                    st.markdown(
                        f'<div class="pd-box-head">{_SEC_ICONS["trend"]}<div class="pd-box-title">Your Performance Over Time</div></div>'
                        '<p class="pd-box-sub">Chronological interview score trend across Overall, HR, and Technical attempts (0–100 scale).</p>',
                        unsafe_allow_html=True,
                    )
                with ch_r:
                    with st.container(key="pd_close_chart_wrap"):
                        if st.button("Close ✕", key="pd_close_graph_over", type="secondary"):
                            st.session_state["pd_active_graph"] = None
                            st.rerun()
                            return
            _render_performance_line_chart(charts["combined_trend"])
    elif active_graph == "comparison":
        with st.container(key="pd_active_chart_card"):
            with st.container(key="pd_active_chart_head"):
                ch_l, ch_r = st.columns([5.0, 1.2], vertical_alignment="center")
                with ch_l:
                    st.markdown(
                        f'<div class="pd-box-head">{_SEC_ICONS["bars"]}<div class="pd-box-title">HR vs Technical Performance</div></div>'
                        '<p class="pd-box-sub">Compare average and best valid scores across interview types.</p>',
                        unsafe_allow_html=True,
                    )
                with ch_r:
                    with st.container(key="pd_close_chart_wrap"):
                        if st.button("Close ✕", key="pd_close_graph_comp", type="secondary"):
                            st.session_state["pd_active_graph"] = None
                            st.rerun()
                            return
            _render_type_comparison_chart(type_comp, charts["type_avg_scores"])

    # -----------------------------------------------------------------
    # 7. IMPROVEMENT JOURNEY & 8. PERSONALISED INSIGHTS
    # -----------------------------------------------------------------
    with st.container(key="pd_mid_row"):
        c_imp, c_ins = st.columns([1.0, 1.15], gap="medium", vertical_alignment="top")
        with c_imp:
            with st.container(key="pd_improve_card"):
                st.markdown(
                    f'<div class="pd-box-head">{_SEC_ICONS["target"]}<div class="pd-box-title">Your Improvement Journey</div></div>'
                    '<p class="pd-box-sub">See how you are progressing between your latest scored attempts.</p>',
                    unsafe_allow_html=True,
                )
                ov = comps["overall"]
                if not ov.get("has_comparison"):
                    latest_lbl = _fmt_score(ov.get("latest_score"), "%")
                    st.markdown(
                        f"""<div class="pd-journey-pair">
<div class="pd-attempt-box"><div class="pd-attempt-lbl">Previous Attempt</div><div class="pd-attempt-val">N/A</div></div>
<div class="pd-journey-arrow">→</div>
<div class="pd-attempt-box"><div class="pd-attempt-lbl">Latest Attempt</div><div class="pd-attempt-val">{latest_lbl}</div></div>
</div>
<p class="pd-box-sub" style="text-align:center !important;margin:0.3rem 0 0 0 !important;">Complete more interviews to see your improvement journey.</p>""",
                        unsafe_allow_html=True,
                    )
                else:
                    diff = ov["score_difference"]
                    if ov["trend"] == "improved":
                        box_cls, val_cls, diff_txt, trend_txt = "pd-attempt-latest", "pd-val-pos", f"+{diff}%", "↑ Improving"
                    elif ov["trend"] == "declined":
                        box_cls, val_cls, diff_txt, trend_txt = "pd-attempt-decline", "pd-val-neg", f"{diff}%", "↓ Declined"
                    else:
                        box_cls, val_cls, diff_txt, trend_txt = "", "pd-val-flat", "0.0%", "→ Unchanged"
                    st.markdown(
                        f"""<div class="pd-journey-pair">
<div class="pd-attempt-box"><div class="pd-attempt-lbl">Previous Attempt</div><div class="pd-attempt-val">{_fmt_score(ov['previous_score'], '%')}</div></div>
<div class="pd-journey-arrow">→</div>
<div class="pd-attempt-box {box_cls}"><div class="pd-attempt-lbl">Latest Attempt</div><div class="pd-attempt-val {val_cls}">{_fmt_score(ov['latest_score'], '%')}</div></div>
</div>
<div class="pd-journey-stats">
<div class="pd-js-tile"><div class="pd-js-val {val_cls}">{diff_txt}</div><div class="pd-js-lbl">Score Difference</div></div>
<div class="pd-js-tile"><div class="pd-js-val {val_cls}">{trend_txt}</div><div class="pd-js-lbl">Performance Trend</div></div>
<div class="pd-js-tile"><div class="pd-js-val">{ov['attempt_count']}</div><div class="pd-js-lbl">Total Attempts</div></div>
</div>""",
                        unsafe_allow_html=True,
                    )

        with c_ins:
            with st.container(key="pd_insights_card"):
                st.markdown(
                    f'<div class="pd-box-head">{_SEC_ICONS["bulb"]}<div class="pd-box-title">Your Personalised Insights</div></div>'
                    '<p class="pd-box-sub">Observations and recommendations grounded strictly in your saved SQLite records.</p>',
                    unsafe_allow_html=True,
                )

                if "pd_active_insight_tab" not in st.session_state or st.session_state["pd_active_insight_tab"] not in ("observations", "recommendations"):
                    st.session_state["pd_active_insight_tab"] = "observations"
                active_insight = st.session_state["pd_active_insight_tab"]

                with st.container(key="pd_insight_tabs_row"):
                    col_obs_btn, col_rec_btn = st.columns([1.0, 1.0], gap="small")
                    with col_obs_btn:
                        obs_state_key = "pd_ins_obs_active" if active_insight == "observations" else "pd_ins_obs_idle"
                        with st.container(key="pd_ins_obs_wrap"):
                            with st.container(key=obs_state_key):
                                if st.button("💡  Your Observations", key="pd_btn_insight_observations", type="secondary", width="stretch"):
                                    if active_insight != "observations":
                                        st.session_state["pd_active_insight_tab"] = "observations"
                                        st.rerun()
                                        return
                    with col_rec_btn:
                        rec_state_key = "pd_ins_rec_active" if active_insight == "recommendations" else "pd_ins_rec_idle"
                        with st.container(key="pd_ins_rec_wrap"):
                            with st.container(key=rec_state_key):
                                if st.button("🎯  Recommendations", key="pd_btn_insight_recommendations", type="secondary", width="stretch"):
                                    if active_insight != "recommendations":
                                        st.session_state["pd_active_insight_tab"] = "recommendations"
                                        st.rerun()
                                        return

                if active_insight == "observations":
                    obs_items = insights.get("observations") or ["Complete more interviews to unlock observations."]
                    obs_html = "".join(
                        f'<li>{_SEC_ICONS["check_cyan"]}<span>{html.escape(o)}</span></li>'
                        for o in obs_items
                    )
                    count_lbl = f"{len(insights.get('observations') or [])} item(s)" if insights.get("observations") else "Getting started"
                    st.markdown(
                        f"""<div class="pd-insight-panel pd-insight-panel-obs" data-insight-panel="observations">
<div class="pd-insight-panel-head">
<span class="pd-insight-panel-title">💡 Your Observations</span>
<span class="pd-insight-count">{count_lbl}</span>
</div>
<ul class="pd-insight-list">{obs_html}</ul>
</div>""",
                        unsafe_allow_html=True,
                    )
                else:
                    rec_items = insights.get("recommendations") or ["Complete more interviews to unlock recommendations."]
                    rec_html = "".join(
                        f'<li>{_SEC_ICONS["check_purple"]}<span>{html.escape(r)}</span></li>'
                        for r in rec_items
                    )
                    count_lbl = f"{len(insights.get('recommendations') or [])} item(s)" if insights.get("recommendations") else "Getting started"
                    st.markdown(
                        f"""<div class="pd-insight-panel pd-insight-panel-rec" data-insight-panel="recommendations">
<div class="pd-insight-panel-head">
<span class="pd-insight-panel-title">🎯 Recommendations</span>
<span class="pd-insight-count">{count_lbl}</span>
</div>
<ul class="pd-insight-list">{rec_html}</ul>
</div>""",
                        unsafe_allow_html=True,
                    )

    # -----------------------------------------------------------------
    # 9. RECENT INTERVIEW ACTIVITY (LATEST 3) & VIEW ALL HISTORY TOGGLE
    # -----------------------------------------------------------------
    show_all = bool(st.session_state.get("pd_show_all_history", False))
    visible_sessions = sessions_desc if show_all else sessions_desc[:3]
    total_count = len(sessions_desc)

    with st.container(key="pd_history_card"):
        with st.container(key="pd_hist_head"):
            hh_l, hh_r = st.columns([4.4, 1.7], vertical_alignment="center")
            with hh_l:
                if show_all:
                    st.markdown(
                        f'<div class="pd-box-head">{_SEC_ICONS["history"]}<div class="pd-box-title">Your Complete Interview History</div></div>'
                        f'<p class="pd-box-sub">Showing all {total_count} completed interview(s), newest first.</p>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="pd-box-head">{_SEC_ICONS["history"]}<div class="pd-box-title">Recent Interview Activity</div></div>'
                        '<p class="pd-box-sub">Your three latest completed interviews.</p>',
                        unsafe_allow_html=True,
                    )
            with hh_r:
                with st.container(key="pd_toggle_hist_wrap"):
                    toggle_lbl = "← Show Latest 3" if show_all else "View All History →"
                    if st.button(toggle_lbl, key="pd_toggle_all_history", type="secondary"):
                        st.session_state["pd_show_all_history"] = not show_all
                        st.rerun()
                        return

        rows_html = []
        for idx, s in enumerate(visible_sessions, start=1):
            itype = str(s.get("interview_type") or "Interview")
            badge = (
                f'<span class="pd-badge pd-badge-hr">{_SEC_ICONS["hr_badge"]}HR Interview</span>'
                if itype == "HR"
                else f'<span class="pd-badge pd-badge-tech">{_SEC_ICONS["tech_badge"]}Technical Interview</span>'
            )
            sc_val = s.get("total_score")
            sc_html = f'<span class="pd-score-pill {_score_pill_class(sc_val)}">{_fmt_score(sc_val, "%")}</span>'
            dt = html.escape(_format_display_date(s.get("interview_date")))
            summ = _compact_summary(s.get("feedback_summary"))
            rows_html.append(
                f"<tr><td>{idx}</td><td>{dt}</td><td>{badge}</td><td>{sc_html}</td><td>{summ}</td></tr>"
            )

        table_markup = (
            f'<table class="pd-hist-table">'
            f'<thead><tr><th>#</th><th>Date &amp; Time</th><th>Interview Type</th><th>Score</th><th>Feedback Summary</th></tr></thead>'
            f'<tbody>{"".join(rows_html)}</tbody>'
            f'</table>'
        )
        if show_all and total_count > 6:
            st.markdown(f'<div class="pd-hist-scroll">{table_markup}</div>', unsafe_allow_html=True)
        else:
            st.markdown(table_markup, unsafe_allow_html=True)

        # Ownership-verified individual interview inspector (preserves pd_selected_session_id contract)
        session_options = {
            s["session_id"]: (
                f"Session #{s['session_id']} — {s['interview_type']} • "
                f"{_format_display_date(s.get('interview_date'))} • "
                f"Score: {_fmt_score(s.get('total_score'))}"
            )
            for s in visible_sessions
        }
        selected_sid = st.selectbox(
            "View Details for an interview session",
            options=list(session_options.keys()),
            format_func=lambda sid: session_options[sid],
            key="pd_selected_session_id",
        )
        if selected_sid is not None:
            details = get_owned_interview_details(int(selected_sid))
            if details is None:
                st.error("Unable to load this interview record.")
            else:
                with st.expander("View Details — Selected Interview Breakdown", expanded=False):
                    st.markdown(
                        f"**{details['interview_type']} Interview — Session #{details['session_id']}**  \n"
                        f"**Date:** {_format_display_date(details.get('interview_date'))} · "
                        f"**Status:** {str(details.get('status', '')).capitalize()} · "
                        f"**Total Score:** {_fmt_score(details.get('total_score'))}"
                    )
                    if details.get("feedback_summary"):
                        st.markdown("**Feedback Summary:**")
                        st.text(details["feedback_summary"])
                    answers = details.get("answers", [])
                    if not answers:
                        st.caption("No individual answers were saved for this session.")
                    else:
                        st.markdown(f"**Saved Questions & Answers ({len(answers)}):**")
                        for q_idx, ans in enumerate(answers, start=1):
                            with st.expander(
                                f"Q{q_idx}: {ans.get('question')} — Score: {_fmt_score(ans.get('score'))}",
                                expanded=False,
                            ):
                                submitted = ans.get("submitted_answer")
                                if submitted:
                                    st.markdown(f"**Submitted Answer:**\n> {submitted}")
                                else:
                                    st.info("No answer text recorded (unanswered or silent).")
                                if ans.get("feedback"):
                                    st.markdown("**Evaluation & Feedback:**")
                                    st.text(ans["feedback"])

        # Exportable tabular summary + recurring feedback themes
        with st.expander("View Detailed Analytics & Recurring Feedback Themes", expanded=False):
            df_export = pd.DataFrame(
                [
                    {
                        "Session #": s["session_id"],
                        "Date & Time": _format_display_date(s.get("interview_date")),
                        "Type": s.get("interview_type"),
                        "Score": _fmt_score(s.get("total_score")),
                        "Status": str(s.get("status", "")).capitalize(),
                        "Feedback Summary": (s.get("feedback_summary") or "").replace("\n", " | ")[:140] or "—",
                    }
                    for s in sessions_desc
                ]
            )
            st.dataframe(df_export, width="stretch", hide_index=True)
            if themes["strengths"] or themes["improvements"]:
                tc1, tc2 = st.columns(2)
                with tc1:
                    st.markdown("**Top Recorded Strengths**")
                    for item in themes["strengths"] or []:
                        st.markdown(f"- {item['text']} *(×{item['count']})*")
                with tc2:
                    st.markdown("**Top Recorded Improvement Areas**")
                    for item in themes["improvements"] or []:
                        st.markdown(f"- {item['text']} *(×{item['count']})*")

    # -----------------------------------------------------------------
    # MOTIVATIONAL ACHIEVEMENT BANNER
    # -----------------------------------------------------------------
    trophy_html = f'<div class="pd-ach-art"><img src="{trophy_url}" alt="Glowing achievement trophy"/></div>' if trophy_url else ""
    st.markdown(
        f"""<div class="pd-ach-banner">
{trophy_html}
<div>
<div class="pd-ach-title">Your Progress Is Your Achievement.</div>
<p class="pd-ach-sub">Keep practising. Keep improving. Keep moving forward.</p>
</div>
</div>""",
        unsafe_allow_html=True,
    )
