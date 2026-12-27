"""Personal Progress Dashboard UI (Phase 5).

Displays real, per-user interview statistics, score trend charts, HR vs
Technical comparisons, previous-attempt deltas, data-driven insights, and a
secure interview history/detail inspector backed strictly by SQLite.
"""

from __future__ import annotations

import html
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

from src.interviewsense.auth import get_current_user
from src.interviewsense.services.progress_dashboard import (
    _format_display_date,
    build_progress_dashboard_data,
    get_owned_interview_details,
)
from src.interviewsense.utils.styling import render_html, scroll_to_top


def _inject_dashboard_css() -> None:
    st.markdown(
        """<style>
div[data-testid="stElementContainer"]:has(#progress-dashboard-marker) {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}
.pd-card {
    background: linear-gradient(145deg, rgba(11, 17, 32, 0.9), rgba(15, 23, 42, 0.92));
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 14px;
    padding: 16px 18px;
    text-align: center;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    margin-bottom: 0.75rem;
}
.pd-card-label {
    color: #94a3b8;
    font-size: 0.8rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-bottom: 4px;
}
.pd-card-value {
    color: #ffffff;
    font-size: 1.7rem;
    font-weight: 800;
    line-height: 1.2;
}
.pd-card-sub {
    color: #7dd3fc;
    font-size: 0.78rem;
    margin-top: 4px;
}
.pd-delta-pos {
    color: #4ade80;
    font-weight: 700;
}
.pd-delta-neg {
    color: #f87171;
    font-weight: 700;
}
.pd-delta-flat {
    color: #facc15;
    font-weight: 700;
}
.pd-panel {
    background: linear-gradient(145deg, rgba(11, 17, 32, 0.88), rgba(15, 23, 42, 0.9));
    border: 1px solid rgba(56, 189, 248, 0.24);
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 0.8rem;
}
.pd-panel-title {
    color: #38bdf8;
    font-size: 1rem;
    font-weight: 700;
    margin-bottom: 8px;
}
.pd-empty {
    background: linear-gradient(145deg, rgba(11, 17, 32, 0.9), rgba(15, 23, 42, 0.92));
    border: 1px solid rgba(56, 189, 248, 0.3);
    border-radius: 18px;
    padding: 2.2rem 2rem;
    text-align: center;
    max-width: 680px;
    margin: 1.5rem auto;
}
.pd-section-sub {
    color: #94a3b8;
    font-size: 0.92rem;
    margin-top: -0.4rem;
    margin-bottom: 0.9rem;
}
</style><div id="progress-dashboard-marker"></div>""",
        unsafe_allow_html=True,
    )


def _fmt_score(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{value}/100"


def _stat_card(label: str, value: str, sub: str = "", accent: str = "#38bdf8") -> None:
    sub_html = f'<div class="pd-card-sub">{html.escape(sub)}</div>' if sub else ""
    render_html(
        f"""
        <div class="pd-card" style="border-color: {accent}44;">
            <div class="pd-card-label">{html.escape(label)}</div>
            <div class="pd-card-value" style="color: {accent};">{html.escape(value)}</div>
            {sub_html}
        </div>
        """
    )


def _render_trend_chart(rows: list[dict[str, Any]], title: str, color: str, show_type: bool = False) -> None:
    if not rows:
        st.info(f"No scored data available yet for {title.lower()}.")
        return

    df = pd.DataFrame(rows)
    if show_type:
        color_enc = alt.Color(
            "interview_type:N",
            scale=alt.Scale(domain=["HR", "Technical"], range=["#38bdf8", "#c084fc"]),
            legend=alt.Legend(title="Type", labelColor="#e2e8f0", titleColor="#cbd5e1"),
        )
        base = alt.Chart(df).encode(
            x=alt.X("attempt:O", title="Scored Attempt #", axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8")),
            y=alt.Y("total_score:Q", title="Score (/100)", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)")),
            tooltip=[
                alt.Tooltip("display_date:N", title="Date"),
                alt.Tooltip("interview_type:N", title="Type"),
                alt.Tooltip("total_score:Q", title="Score"),
            ],
        )
        chart = (
            base.mark_line(stroke="#7dd3fc", strokeWidth=2.5)
            + base.mark_circle(size=90).encode(color=color_enc)
        )
    else:
        chart = (
            alt.Chart(df)
            .mark_line(point=alt.OverlayMarkDef(color=color, size=85), stroke=color, strokeWidth=2.8)
            .encode(
                x=alt.X("attempt:O", title="Scored Attempt #", axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8")),
                y=alt.Y("total_score:Q", title="Score (/100)", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)")),
                tooltip=[
                    alt.Tooltip("display_date:N", title="Date"),
                    alt.Tooltip("total_score:Q", title="Score"),
                ],
            )
        )

    chart = (
        chart.properties(height=260, title=alt.TitleParams(title, color="#f8fafc", fontSize=14, anchor="start"))
        .configure_view(strokeWidth=0, fill="rgba(11,17,32,0.55)")
        .configure(background="transparent")
    )
    st.altair_chart(chart, use_container_width=True)


def _render_attempt_card(title: str, comp: dict[str, Any], accent: str) -> None:
    if not comp.get("has_comparison"):
        count = comp.get("attempt_count", 0)
        latest = _fmt_score(comp.get("latest_score"))
        render_html(
            f"""
            <div class="pd-panel" style="border-color: {accent}44;">
                <div class="pd-panel-title" style="color: {accent};">{html.escape(title)}</div>
                <div style="color: #cbd5e1; font-size: 0.9rem;">
                    <strong>Attempts:</strong> {count}<br/>
                    <strong>Latest Score:</strong> {html.escape(latest)}<br/>
                    <span style="color: #94a3b8;">Complete at least 2 scored attempts to compare progress.</span>
                </div>
            </div>
            """
        )
        return

    diff = comp["score_difference"]
    if comp["trend"] == "improved":
        badge_cls, badge_txt = "pd-delta-pos", f"▲ +{diff} pts (Improved)"
    elif comp["trend"] == "declined":
        badge_cls, badge_txt = "pd-delta-neg", f"▼ {diff} pts (Declined)"
    else:
        badge_cls, badge_txt = "pd-delta-flat", "● 0.0 pts (Unchanged)"

    render_html(
        f"""
        <div class="pd-panel" style="border-color: {accent}55;">
            <div class="pd-panel-title" style="color: {accent};">{html.escape(title)}</div>
            <div style="color: #e2e8f0; font-size: 0.92rem; line-height: 1.7;">
                <strong>Attempts:</strong> {comp['attempt_count']}<br/>
                <strong>Previous Score:</strong> {comp['previous_score']}/100<br/>
                <strong>Latest Score:</strong> {comp['latest_score']}/100<br/>
                <strong>Change:</strong> <span class="{badge_cls}">{html.escape(badge_txt)}</span>
            </div>
        </div>
        """
    )


def render_progress_dashboard_page() -> None:
    """Render the Personal Progress Dashboard for the currently logged-in user."""
    _inject_dashboard_css()
    st.markdown('<div id="top-anchor"></div>', unsafe_allow_html=True)

    user = get_current_user()
    if user is None:
        st.session_state.current_page = "login"
        st.rerun()
        return

    display_name = html.escape(str(user.get("name") or user.get("email") or "Candidate"))

    col_back, col_title, col_action = st.columns([1.4, 4.4, 1.8], vertical_alignment="center")
    with col_back:
        if st.button("← Back to Home", key="pd_back_home", type="secondary"):
            st.session_state.current_page = "landing"
            st.session_state.current_tab = "Home"
            scroll_to_top()
            st.rerun()
            return
    with col_title:
        st.title("📊 Personal Progress Dashboard")
    with col_action:
        if st.button("🎯 New Interview", key="pd_start_interview", type="primary", use_container_width=True):
            st.session_state.current_page = "mode_selection"
            scroll_to_top()
            st.rerun()
            return

    st.markdown(
        f"<p class='pd-section-sub' style='text-align:center;'>Tracking real completed interview results for <strong>{display_name}</strong>.</p>",
        unsafe_allow_html=True,
    )

    data = build_progress_dashboard_data()

    # Friendly empty state for new users
    if not data["has_history"]:
        render_html(
            """
            <div class="pd-empty">
                <div style="font-size: 3rem; margin-bottom: 0.6rem;">📈</div>
                <h2 style="color: #38bdf8; margin-bottom: 0.5rem;">No Completed Interviews Yet</h2>
                <p style="color: #cbd5e1; font-size: 0.98rem; line-height: 1.6;">
                    Once you complete an HR Mock Interview or Technical Interview, your scores,
                    trends, comparisons, and personalised feedback insights will appear here automatically.
                </p>
            </div>
            """
        )
        c1, c2, c3 = st.columns([1.2, 1.6, 1.2])
        with c2:
            if st.button("Start Your First Interview", key="pd_empty_start", type="primary", use_container_width=True):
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

    # -----------------------------------------------------------------
    # A. Overall Statistics
    # -----------------------------------------------------------------
    st.subheader("📌 Overall Statistics")
    row1 = st.columns(3)
    with row1[0]:
        _stat_card("Total Completed", str(stats["total_completed"]), "Completed interviews", "#38bdf8")
    with row1[1]:
        _stat_card("HR Interviews", str(stats["hr_count"]), "Behavioural & HR", "#7dd3fc")
    with row1[2]:
        _stat_card("Technical Interviews", str(stats["technical_count"]), "Domain & skills", "#c084fc")

    row2 = st.columns(3)
    with row2[0]:
        avg_sub = f"From {stats['scored_count']} scored attempt(s)" if stats["scored_count"] else "No scores yet"
        _stat_card("Average Score", _fmt_score(stats["average_score"]), avg_sub, "#4ade80")
    with row2[1]:
        _stat_card("Best Score", _fmt_score(stats["best_score"]), "Personal best", "#facc15")
    with row2[2]:
        latest_sub = (
            f"{stats['latest_type']} • {_format_display_date(stats['latest_date'])}"
            if stats.get("latest_type")
            else ""
        )
        _stat_card("Most Recent Score", _fmt_score(stats["latest_score"]), latest_sub, "#38bdf8")

    st.write("---")

    # -----------------------------------------------------------------
    # B. Score Graphs
    # -----------------------------------------------------------------
    st.subheader("📈 Performance Trends & Distribution")
    st.markdown(
        "<p class='pd-section-sub'>Charts are plotted chronologically using your actual completed interview scores.</p>",
        unsafe_allow_html=True,
    )

    tab_overall, tab_hr, tab_tech, tab_dist = st.tabs(
        ["Overall Score Trend", "HR Score Trend", "Technical Score Trend", "Count & Distribution"]
    )
    with tab_overall:
        _render_trend_chart(charts["overall_trend"], "Overall Interview Score Over Time", "#38bdf8", show_type=True)
    with tab_hr:
        _render_trend_chart(charts["hr_trend"], "HR Interview Score Over Time", "#7dd3fc")
    with tab_tech:
        _render_trend_chart(charts["technical_trend"], "Technical Interview Score Over Time", "#c084fc")
    with tab_dist:
        c_left, c_right = st.columns(2)
        with c_left:
            cnt_df = pd.DataFrame(charts["type_counts"])
            cnt_chart = (
                alt.Chart(cnt_df)
                .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                .encode(
                    x=alt.X("interview_type:N", title="Interview Type", axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8")),
                    y=alt.Y("count:Q", title="Completed Count", axis=alt.Axis(tickMinStep=1, labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)")),
                    color=alt.Color("interview_type:N", scale=alt.Scale(domain=["HR", "Technical"], range=["#38bdf8", "#c084fc"]), legend=None),
                    tooltip=["interview_type:N", "count:Q"],
                )
                .properties(height=240, title=alt.TitleParams("Completed Interviews by Type", color="#f8fafc", fontSize=14, anchor="start"))
                .configure_view(strokeWidth=0, fill="rgba(11,17,32,0.55)")
                .configure(background="transparent")
            )
            st.altair_chart(cnt_chart, use_container_width=True)

        with c_right:
            dist_df = pd.DataFrame(charts["score_distribution"])
            if int(dist_df["count"].sum()) == 0:
                st.info("No numeric scores available yet to plot score distribution.")
            else:
                dist_chart = (
                    alt.Chart(dist_df)
                    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#4ade80")
                    .encode(
                        x=alt.X("band:N", sort=list(dist_df["band"]), title="Score Range", axis=alt.Axis(labelAngle=-18, labelColor="#cbd5e1", titleColor="#94a3b8")),
                        y=alt.Y("count:Q", title="Sessions", axis=alt.Axis(tickMinStep=1, labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)")),
                        tooltip=["band:N", "count:Q"],
                    )
                    .properties(height=240, title=alt.TitleParams("Score Distribution", color="#f8fafc", fontSize=14, anchor="start"))
                    .configure_view(strokeWidth=0, fill="rgba(11,17,32,0.55)")
                    .configure(background="transparent")
                )
                st.altair_chart(dist_chart, use_container_width=True)

    st.write("---")

    # -----------------------------------------------------------------
    # C. HR vs Technical Comparison
    # -----------------------------------------------------------------
    st.subheader("⚖️ HR vs Technical Comparison")
    c_hr, c_tech = st.columns(2)
    with c_hr:
        hr_s = type_comp["HR"]
        render_html(
            f"""
            <div class="pd-panel" style="border-color: rgba(56,189,248,0.4);">
                <div class="pd-panel-title">💬 HR Interviews</div>
                <div style="color:#e2e8f0; font-size:0.95rem; line-height:1.8;">
                    <strong>Completed:</strong> {hr_s['count']}<br/>
                    <strong>Average Score:</strong> {html.escape(_fmt_score(hr_s['average_score']))}<br/>
                    <strong>Best Score:</strong> {html.escape(_fmt_score(hr_s['best_score']))}
                </div>
            </div>
            """
        )
    with c_tech:
        tech_s = type_comp["Technical"]
        render_html(
            f"""
            <div class="pd-panel" style="border-color: rgba(192,132,252,0.4);">
                <div class="pd-panel-title" style="color:#c084fc;">💻 Technical Interviews</div>
                <div style="color:#e2e8f0; font-size:0.95rem; line-height:1.8;">
                    <strong>Completed:</strong> {tech_s['count']}<br/>
                    <strong>Average Score:</strong> {html.escape(_fmt_score(tech_s['average_score']))}<br/>
                    <strong>Best Score:</strong> {html.escape(_fmt_score(tech_s['best_score']))}
                </div>
            </div>
            """
        )

    if type_comp["can_compare"]:
        comp_df = pd.DataFrame(charts["type_avg_scores"])
        comp_chart = (
            alt.Chart(comp_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
            .encode(
                x=alt.X("metric:N", title="", axis=alt.Axis(labelColor="#e2e8f0", labelAngle=0)),
                y=alt.Y("score:Q", title="Score (/100)", scale=alt.Scale(domain=[0, 100]), axis=alt.Axis(labelColor="#cbd5e1", titleColor="#94a3b8", gridColor="rgba(148,163,184,0.18)")),
                xOffset="interview_type:N",
                color=alt.Color("interview_type:N", scale=alt.Scale(domain=["HR", "Technical"], range=["#38bdf8", "#c084fc"]), legend=alt.Legend(title="Type", labelColor="#e2e8f0", titleColor="#cbd5e1")),
                tooltip=["interview_type:N", "metric:N", "score:Q"],
            )
            .properties(height=250, title=alt.TitleParams("HR vs Technical: Average & Best Scores", color="#f8fafc", fontSize=14, anchor="start"))
            .configure_view(strokeWidth=0, fill="rgba(11,17,32,0.55)")
            .configure(background="transparent")
        )
        st.altair_chart(comp_chart, use_container_width=True)
    else:
        st.info(
            "Insufficient data for a side-by-side HR vs Technical score comparison. "
            "Complete at least one scored HR interview and one scored Technical interview."
        )

    st.write("---")

    # -----------------------------------------------------------------
    # D. Previous-Attempt Comparison
    # -----------------------------------------------------------------
    st.subheader("🔁 Previous-Attempt Comparison")
    cc1, cc2, cc3 = st.columns(3)
    with cc1:
        _render_attempt_card("Overall Progress", comps["overall"], "#38bdf8")
    with cc2:
        _render_attempt_card("HR Progress", comps["HR"], "#7dd3fc")
    with cc3:
        _render_attempt_card("Technical Progress", comps["Technical"], "#c084fc")

    st.write("---")

    # -----------------------------------------------------------------
    # E. Personalised Insights (Observations vs Recommendations)
    # -----------------------------------------------------------------
    st.subheader("💡 Personalised Data-Driven Insights")
    st.markdown(
        "<p class='pd-section-sub'>Generated directly from your saved scores, attempt history, and stored answer feedback.</p>",
        unsafe_allow_html=True,
    )
    ci1, ci2 = st.columns(2)
    with ci1:
        st.markdown("#### 🔍 Observations")
        if insights["observations"]:
            for obs in insights["observations"]:
                st.info(obs)
        else:
            st.caption("No observations available yet.")
    with ci2:
        st.markdown("#### 🎯 Recommendations")
        if insights["recommendations"]:
            for rec in insights["recommendations"]:
                st.success(rec)
        else:
            st.caption("Complete additional interviews to unlock targeted recommendations.")

    if themes["strengths"] or themes["improvements"]:
        with st.expander("📋 Recurring Themes from Saved Answer Feedback", expanded=False):
            tc1, tc2 = st.columns(2)
            with tc1:
                st.markdown("**Top Recorded Strengths**")
                if themes["strengths"]:
                    for item in themes["strengths"]:
                        st.markdown(f"- {item['text']} *(×{item['count']})*")
                else:
                    st.caption("No recurring strengths recorded yet.")
            with tc2:
                st.markdown("**Top Recorded Improvement Areas**")
                if themes["improvements"]:
                    for item in themes["improvements"]:
                        st.markdown(f"- {item['text']} *(×{item['count']})*")
                else:
                    st.caption("No recurring improvement areas recorded yet.")

    st.write("---")

    # -----------------------------------------------------------------
    # F. Interview History & Individual Detail Inspector
    # -----------------------------------------------------------------
    st.subheader("🗂️ Interview History")
    sessions_desc = data["sessions_desc"]

    table_rows = []
    for s in sessions_desc:
        summary_text = (s.get("feedback_summary") or "").replace("\n", " | ")
        if len(summary_text) > 120:
            summary_text = summary_text[:117] + "..."
        table_rows.append(
            {
                "Session #": s["session_id"],
                "Date & Time": _format_display_date(s.get("interview_date")),
                "Type": s.get("interview_type"),
                "Score": _fmt_score(s.get("total_score")),
                "Status": str(s.get("status", "")).capitalize(),
                "Feedback Summary": summary_text or "—",
            }
        )
    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

    st.markdown("#### Inspect an Individual Interview")
    session_options = {
        s["session_id"]: (
            f"Session #{s['session_id']} — {s['interview_type']} • "
            f"{_format_display_date(s.get('interview_date'))} • "
            f"Score: {_fmt_score(s.get('total_score'))}"
        )
        for s in sessions_desc
    }
    selected_sid = st.selectbox(
        "Select an interview session to inspect",
        options=list(session_options.keys()),
        format_func=lambda sid: session_options[sid],
        key="pd_selected_session_id",
    )

    if selected_sid is not None:
        details = get_owned_interview_details(int(selected_sid))
        if details is None:
            st.error("Unable to load this interview record.")
        else:
            with st.container(border=True):
                st.markdown(
                    f"**{details['interview_type']} Interview — Session #{details['session_id']}**  \n"
                    f"**Date:** {_format_display_date(details.get('interview_date'))} · "
                    f"**Status:** {str(details.get('status', '')).capitalize()} · "
                    f"**Total Score:** {_fmt_score(details.get('total_score'))}"
                )
                if details.get("feedback_summary"):
                    st.markdown("**Overall Feedback Summary:**")
                    st.text(details["feedback_summary"])

                answers = details.get("answers", [])
                if not answers:
                    st.caption("No individual answers were saved for this session.")
                else:
                    st.markdown(f"**Saved Questions & Answers ({len(answers)}):**")
                    for idx, ans in enumerate(answers, start=1):
                        score_lbl = _fmt_score(ans.get("score"))
                        with st.expander(
                            f"Q{idx}: {ans.get('question')} — Score: {score_lbl}",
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
