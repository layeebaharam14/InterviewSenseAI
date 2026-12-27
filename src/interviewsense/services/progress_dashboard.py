"""Personal Progress Dashboard calculation and retrieval service (Phase 5).

Reuses Phase 3 authentication (``get_current_user_id``) and Phase 4 interview
history helpers (``get_user_interview_history``, ``get_user_interview_details``)
so all statistics, charts, comparisons, and insights reflect the authenticated
user's real completed SQLite records with strict ownership isolation.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any, Optional

from src.interviewsense.auth import get_current_user_id
from src.interviewsense.database.connection import PathLike
from src.interviewsense.services.interview_history import (
    get_user_interview_details,
    get_user_interview_history,
)

# Placeholder strings produced by existing evaluators that should not be counted as recurring gaps.
_IGNORED_FEEDBACK_ITEMS = frozenset(
    {
        "none",
        "n/a",
        "all major reference points were addressed.",
        "question completed during the interview session.",
    }
)


def _is_valid_score(value: Any) -> bool:
    return (
        value is not None
        and not isinstance(value, bool)
        and isinstance(value, (int, float))
    )


def _format_display_date(iso_str: Optional[str]) -> str:
    if not iso_str:
        return "Unknown Date"
    raw = str(iso_str).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%b %d, %Y %H:%M")
        except ValueError:
            continue
    return raw


def _parse_sort_key(session: dict[str, Any]) -> tuple[str, int]:
    return (str(session.get("interview_date") or ""), int(session.get("session_id") or 0))


def _dedupe_sessions(sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[int] = set()
    unique: list[dict[str, Any]] = []
    for s in sessions:
        sid = s.get("session_id")
        if isinstance(sid, int):
            if sid in seen:
                continue
            seen.add(sid)
        unique.append(s)
    return unique


def _resolve_uid(
    explicit_user_id: Optional[int],
    *,
    db_path: Optional[PathLike] = None,
) -> Optional[int]:
    if explicit_user_id is not None:
        if (
            isinstance(explicit_user_id, bool)
            or not isinstance(explicit_user_id, int)
            or explicit_user_id <= 0
        ):
            return None
        return explicit_user_id
    return get_current_user_id(db_path=db_path)


def get_completed_user_sessions(
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
) -> list[dict[str, Any]]:
    """Retrieve unique completed interview sessions for the authenticated user.

    Excludes ``in_progress`` and ``cancelled`` records and orders chronologically
    ascending (oldest first) for accurate trends and comparisons.
    """
    uid = _resolve_uid(user_id, db_path=db_path)
    if uid is None:
        return []

    raw_sessions = get_user_interview_history(
        user_id=uid,
        status="completed",
        db_path=db_path,
    )
    completed = [s for s in _dedupe_sessions(raw_sessions) if s.get("status") == "completed"]
    completed.sort(key=_parse_sort_key)
    return completed


def calculate_overall_statistics(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute overall dashboard KPIs from completed sessions (NULL scores excluded from averages)."""
    completed = [s for s in _dedupe_sessions(sessions) if s.get("status") == "completed"]
    completed.sort(key=_parse_sort_key)

    total_completed = len(completed)
    hr_count = sum(1 for s in completed if s.get("interview_type") == "HR")
    technical_count = sum(1 for s in completed if s.get("interview_type") == "Technical")

    valid_scores = [float(s["total_score"]) for s in completed if _is_valid_score(s.get("total_score"))]
    average_score = round(sum(valid_scores) / len(valid_scores), 1) if valid_scores else None
    best_score = round(max(valid_scores), 1) if valid_scores else None

    latest_session = completed[-1] if completed else None
    latest_score = (
        round(float(latest_session["total_score"]), 1)
        if latest_session is not None and _is_valid_score(latest_session.get("total_score"))
        else None
    )

    return {
        "total_completed": total_completed,
        "hr_count": hr_count,
        "technical_count": technical_count,
        "scored_count": len(valid_scores),
        "average_score": average_score,
        "best_score": best_score,
        "latest_score": latest_score,
        "latest_date": latest_session.get("interview_date") if latest_session else None,
        "latest_type": latest_session.get("interview_type") if latest_session else None,
        "latest_session_id": latest_session.get("session_id") if latest_session else None,
    }


def calculate_attempt_comparison(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare the latest two scored completed attempts chronologically."""
    completed = [s for s in _dedupe_sessions(sessions) if s.get("status") == "completed"]
    completed.sort(key=_parse_sort_key)

    scored = [s for s in completed if _is_valid_score(s.get("total_score"))]
    attempt_count = len(completed)

    if len(scored) < 2:
        latest = scored[-1] if scored else (completed[-1] if completed else None)
        return {
            "attempt_count": attempt_count,
            "scored_attempt_count": len(scored),
            "has_comparison": False,
            "previous_score": None,
            "latest_score": round(float(scored[-1]["total_score"]), 1) if scored else None,
            "score_difference": None,
            "trend": "insufficient_data",
            "previous_date": None,
            "latest_date": latest.get("interview_date") if latest else None,
            "previous_type": None,
            "latest_type": latest.get("interview_type") if latest else None,
            "previous_session_id": None,
            "latest_session_id": latest.get("session_id") if latest else None,
        }

    prev_s = scored[-2]
    last_s = scored[-1]
    prev_score = round(float(prev_s["total_score"]), 1)
    last_score = round(float(last_s["total_score"]), 1)
    diff = round(last_score - prev_score, 1)

    if diff > 0:
        trend = "improved"
    elif diff < 0:
        trend = "declined"
    else:
        trend = "unchanged"

    return {
        "attempt_count": attempt_count,
        "scored_attempt_count": len(scored),
        "has_comparison": True,
        "previous_score": prev_score,
        "latest_score": last_score,
        "score_difference": diff,
        "trend": trend,
        "previous_date": prev_s.get("interview_date"),
        "latest_date": last_s.get("interview_date"),
        "previous_type": prev_s.get("interview_type"),
        "latest_type": last_s.get("interview_type"),
        "previous_session_id": prev_s.get("session_id"),
        "latest_session_id": last_s.get("session_id"),
    }


def _summarize_bucket(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [float(s["total_score"]) for s in sessions if _is_valid_score(s.get("total_score"))]
    latest_score = (
        round(float(sessions[-1]["total_score"]), 1)
        if sessions and _is_valid_score(sessions[-1].get("total_score"))
        else None
    )
    return {
        "count": len(sessions),
        "scored_count": len(scores),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "best_score": round(max(scores), 1) if scores else None,
        "latest_score": latest_score,
    }


def calculate_type_comparison(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare HR vs Technical completed interview performance (NULL scores excluded)."""
    completed = [s for s in _dedupe_sessions(sessions) if s.get("status") == "completed"]
    completed.sort(key=_parse_sort_key)

    hr_sessions = [s for s in completed if s.get("interview_type") == "HR"]
    tech_sessions = [s for s in completed if s.get("interview_type") == "Technical"]

    hr_stats = _summarize_bucket(hr_sessions)
    tech_stats = _summarize_bucket(tech_sessions)

    can_compare = (
        hr_stats["average_score"] is not None
        and tech_stats["average_score"] is not None
    )
    higher_type: Optional[str] = None
    avg_diff: Optional[float] = None
    if can_compare:
        avg_diff = round(hr_stats["average_score"] - tech_stats["average_score"], 1)
        if avg_diff > 0:
            higher_type = "HR"
        elif avg_diff < 0:
            higher_type = "Technical"
        else:
            higher_type = "tie"

    return {
        "HR": hr_stats,
        "Technical": tech_stats,
        "can_compare": can_compare,
        "higher_average_type": higher_type,
        "average_difference": abs(avg_diff) if avg_diff is not None else None,
    }


def _to_trend_rows(sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    attempt = 0
    for s in sessions:
        if not _is_valid_score(s.get("total_score")):
            continue
        attempt += 1
        rows.append(
            {
                "attempt": attempt,
                "session_id": s.get("session_id"),
                "interview_date": s.get("interview_date"),
                "display_date": _format_display_date(s.get("interview_date")),
                "interview_type": s.get("interview_type"),
                "total_score": round(float(s["total_score"]), 1),
            }
        )
    return rows


def build_chart_data(
    sessions: list[dict[str, Any]],
    type_comparison: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Generate clean, chronological chart datasets strictly from real DB rows."""
    completed = [s for s in _dedupe_sessions(sessions) if s.get("status") == "completed"]
    completed.sort(key=_parse_sort_key)

    hr_sessions = [s for s in completed if s.get("interview_type") == "HR"]
    tech_sessions = [s for s in completed if s.get("interview_type") == "Technical"]

    if type_comparison is None:
        type_comparison = calculate_type_comparison(completed)

    type_avg_scores: list[dict[str, Any]] = []
    for label in ("HR", "Technical"):
        avg = type_comparison[label]["average_score"]
        best = type_comparison[label]["best_score"]
        if avg is not None:
            type_avg_scores.append(
                {
                    "interview_type": label,
                    "metric": "Average Score",
                    "score": avg,
                }
            )
        if best is not None:
            type_avg_scores.append(
                {
                    "interview_type": label,
                    "metric": "Best Score",
                    "score": best,
                }
            )

    buckets = [
        ("0–39 (Needs Work)", 0.0, 39.999),
        ("40–59 (Developing)", 40.0, 59.999),
        ("60–74 (Good)", 60.0, 74.999),
        ("75–89 (Very Good)", 75.0, 89.999),
        ("90–100 (Excellent)", 90.0, 100.0),
    ]
    valid_scores = [float(s["total_score"]) for s in completed if _is_valid_score(s.get("total_score"))]
    distribution = []
    for label, low, high in buckets:
        count = sum(1 for sc in valid_scores if low <= sc <= high)
        distribution.append({"band": label, "count": count})

    overall_trend = _to_trend_rows(completed)
    hr_trend = _to_trend_rows(hr_sessions)
    tech_trend = _to_trend_rows(tech_sessions)

    # Combined multi-series dataset aligned to overall chronological attempt order
    combined_trend: list[dict[str, Any]] = []
    for row in overall_trend:
        combined_trend.append({**row, "series": "Overall"})
        if row.get("interview_type") == "HR":
            combined_trend.append({**row, "series": "HR"})
        elif row.get("interview_type") == "Technical":
            combined_trend.append({**row, "series": "Technical"})

    return {
        "overall_trend": overall_trend,
        "hr_trend": hr_trend,
        "technical_trend": tech_trend,
        "combined_trend": combined_trend,
        "type_counts": [
            {"interview_type": "HR", "count": len(hr_sessions)},
            {"interview_type": "Technical", "count": len(tech_sessions)},
        ],
        "type_avg_scores": type_avg_scores,
        "score_distribution": distribution,
    }


def _split_feedback_items(text: str) -> list[str]:
    return [item.strip() for item in text.split(";") if item.strip()]


def extract_feedback_themes(
    sessions: list[dict[str, Any]],
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    max_items: int = 5,
) -> dict[str, list[dict[str, Any]]]:
    """Extract recurring strengths and improvement areas from stored answer feedback."""
    uid = _resolve_uid(user_id, db_path=db_path)
    if uid is None or not sessions:
        return {"strengths": [], "improvements": []}

    strength_counter: Counter[str] = Counter()
    improvement_counter: Counter[str] = Counter()

    for session in _dedupe_sessions(sessions):
        sid = session.get("session_id")
        if not isinstance(sid, int):
            continue
        details = get_user_interview_details(sid, user_id=uid, db_path=db_path)
        if not details:
            continue
        for ans in details.get("answers", []):
            feedback_text = ans.get("feedback") or ""
            for raw_line in str(feedback_text).splitlines():
                line = raw_line.strip()
                if line.startswith("What Went Well:"):
                    payload = line[len("What Went Well:") :].strip()
                    for item in _split_feedback_items(payload):
                        if item.lower() not in _IGNORED_FEEDBACK_ITEMS:
                            strength_counter[item] += 1
                elif line.startswith("What to Improve:"):
                    payload = line[len("What to Improve:") :].strip()
                    for item in _split_feedback_items(payload):
                        if item.lower() not in _IGNORED_FEEDBACK_ITEMS:
                            improvement_counter[item] += 1
                elif line.startswith("Areas to Improve:"):
                    payload = line[len("Areas to Improve:") :].strip()
                    for item in _split_feedback_items(payload):
                        if item.lower() not in _IGNORED_FEEDBACK_ITEMS:
                            improvement_counter[item] += 1
                elif line.startswith("Missing Points:"):
                    payload = line[len("Missing Points:") :].strip()
                    for item in _split_feedback_items(payload):
                        if item.lower() not in _IGNORED_FEEDBACK_ITEMS:
                            improvement_counter[item] += 1

    return {
        "strengths": [
            {"text": text, "count": count}
            for text, count in strength_counter.most_common(max_items)
        ],
        "improvements": [
            {"text": text, "count": count}
            for text, count in improvement_counter.most_common(max_items)
        ],
    }


def generate_progress_insights(
    overall_stats: dict[str, Any],
    type_comparison: dict[str, Any],
    overall_comparison: dict[str, Any],
    hr_comparison: dict[str, Any],
    technical_comparison: dict[str, Any],
    chart_data: dict[str, Any],
    feedback_themes: dict[str, list[dict[str, Any]]],
) -> dict[str, list[str]]:
    """Generate factual observations and grounded recommendations from saved data."""
    observations: list[str] = []
    recommendations: list[str] = []

    total = overall_stats.get("total_completed", 0)
    if total == 0:
        return {"observations": [], "recommendations": []}

    # 1. Latest vs previous attempt observation
    if overall_comparison.get("has_comparison"):
        diff = overall_comparison["score_difference"]
        trend = overall_comparison["trend"]
        prev_s = overall_comparison["previous_score"]
        last_s = overall_comparison["latest_score"]
        if trend == "improved":
            observations.append(
                f"Your latest interview score ({last_s}/100) improved by +{diff} points "
                f"compared with your previous scored attempt ({prev_s}/100)."
            )
            recommendations.append(
                "Keep reinforcing the preparation approach that drove your latest score gain."
            )
        elif trend == "declined":
            observations.append(
                f"Your latest interview score ({last_s}/100) was {diff} points lower "
                f"than your previous scored attempt ({prev_s}/100)."
            )
            recommendations.append(
                "Review the detailed feedback from your most recent interview before your next attempt."
            )
        else:
            observations.append(
                f"Your latest interview score ({last_s}/100) matched your previous scored attempt ({prev_s}/100)."
            )
    else:
        observations.append(
            "Only one scored interview attempt is recorded so far; complete another scored "
            "interview to track improvement between attempts."
        )
        recommendations.append(
            "Complete at least one more interview to unlock attempt-over-attempt trend comparisons."
        )

    # 2. Recent trend across last 3 scored sessions (if >= 3)
    trend_rows = chart_data.get("overall_trend", [])
    if len(trend_rows) >= 3:
        recent_scores = [r["total_score"] for r in trend_rows[-3:]]
        spread = round(max(recent_scores) - min(recent_scores), 1)
        if recent_scores[0] < recent_scores[1] < recent_scores[2]:
            observations.append(
                f"Your last 3 scored interviews show a consistent upward trend: "
                f"{recent_scores[0]} → {recent_scores[1]} → {recent_scores[2]}."
            )
        elif recent_scores[0] > recent_scores[1] > recent_scores[2]:
            observations.append(
                f"Your last 3 scored interviews show a downward trend: "
                f"{recent_scores[0]} → {recent_scores[1]} → {recent_scores[2]}."
            )
            recommendations.append(
                "Pause to inspect recurring gaps across your last three sessions before attempting another round."
            )
        elif spread <= 5.0:
            observations.append(
                f"Your performance has remained consistent across your last 3 scored attempts "
                f"(within a {spread}-point range)."
            )

    # 3. HR vs Technical comparison
    if type_comparison.get("can_compare"):
        hr_avg = type_comparison["HR"]["average_score"]
        tech_avg = type_comparison["Technical"]["average_score"]
        higher = type_comparison["higher_average_type"]
        avg_diff = type_comparison["average_difference"]
        if higher == "HR":
            observations.append(
                f"Your HR average ({hr_avg}/100) is {avg_diff} points higher than "
                f"your Technical average ({tech_avg}/100)."
            )
            recommendations.append(
                "Dedicate extra practice sessions to Technical interviews to narrow the gap."
            )
        elif higher == "Technical":
            observations.append(
                f"Your Technical average ({tech_avg}/100) is {avg_diff} points higher than "
                f"your HR average ({hr_avg}/100)."
            )
            recommendations.append(
                "Schedule additional HR mock interviews to strengthen behavioural delivery alongside technical depth."
            )
        else:
            observations.append(
                f"Your HR and Technical averages are evenly balanced at {hr_avg}/100."
            )

    # 4. Practice volume balance
    hr_count = overall_stats.get("hr_count", 0)
    tech_count = overall_stats.get("technical_count", 0)
    if hr_count > 0 and tech_count == 0:
        observations.append(
            f"You have completed {hr_count} HR interview(s) and 0 Technical interviews."
        )
        recommendations.append(
            "Try a Technical interview to benchmark your domain knowledge alongside your HR skills."
        )
    elif tech_count > 0 and hr_count == 0:
        observations.append(
            f"You have completed {tech_count} Technical interview(s) and 0 HR interviews."
        )
        recommendations.append(
            "Try an HR mock interview to evaluate communication, confidence, and composure."
        )
    elif hr_count > tech_count:
        observations.append(
            f"You have completed more HR interviews ({hr_count}) than Technical interviews ({tech_count})."
        )
    elif tech_count > hr_count:
        observations.append(
            f"You have completed more Technical interviews ({tech_count}) than HR interviews ({hr_count})."
        )

    # 5. Consistency inside Technical/HR attempts when available
    if technical_comparison.get("has_comparison") and technical_comparison["trend"] == "improved":
        observations.append(
            f"In Technical interviews, your score rose from "
            f"{technical_comparison['previous_score']}/100 to {technical_comparison['latest_score']}/100."
        )
    if hr_comparison.get("has_comparison") and hr_comparison["trend"] == "improved":
        observations.append(
            f"In HR interviews, your score rose from "
            f"{hr_comparison['previous_score']}/100 to {hr_comparison['latest_score']}/100."
        )

    # 6. Recurring stored answer feedback
    strengths = feedback_themes.get("strengths", [])
    if strengths:
        top_strength = strengths[0]
        if top_strength["count"] >= 2:
            observations.append(
                f"Recurring strength noted {top_strength['count']} times in saved feedback: "
                f"\"{top_strength['text']}\""
            )

    improvements = feedback_themes.get("improvements", [])
    if improvements:
        top_imp = improvements[0]
        if top_imp["count"] >= 2:
            observations.append(
                f"Recurring improvement area noted {top_imp['count']} times in saved feedback: "
                f"\"{top_imp['text']}\""
            )
            recommendations.append(
                f"Target your most repeated feedback item next: \"{top_imp['text']}\""
            )
        else:
            recommendations.append(
                f"Based on saved answer feedback, consider working on: \"{top_imp['text']}\""
            )

    return {
        "observations": observations,
        "recommendations": recommendations,
    }


def build_progress_dashboard_data(
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
) -> dict[str, Any]:
    """Assemble the complete Personal Progress Dashboard payload for the logged-in user."""
    uid = _resolve_uid(user_id, db_path=db_path)
    sessions_asc = get_completed_user_sessions(user_id=uid, db_path=db_path)
    sessions_desc = list(reversed(sessions_asc))

    hr_asc = [s for s in sessions_asc if s.get("interview_type") == "HR"]
    tech_asc = [s for s in sessions_asc if s.get("interview_type") == "Technical"]

    overall_stats = calculate_overall_statistics(sessions_asc)
    type_comparison = calculate_type_comparison(sessions_asc)
    overall_comparison = calculate_attempt_comparison(sessions_asc)
    hr_comparison = calculate_attempt_comparison(hr_asc)
    tech_comparison = calculate_attempt_comparison(tech_asc)
    chart_data = build_chart_data(sessions_asc, type_comparison=type_comparison)
    feedback_themes = extract_feedback_themes(sessions_asc, user_id=uid, db_path=db_path)
    insights = generate_progress_insights(
        overall_stats,
        type_comparison,
        overall_comparison,
        hr_comparison,
        tech_comparison,
        chart_data,
        feedback_themes,
    )

    return {
        "has_history": len(sessions_asc) > 0,
        "sessions_asc": sessions_asc,
        "sessions_desc": sessions_desc,
        "overall_stats": overall_stats,
        "type_comparison": type_comparison,
        "attempt_comparisons": {
            "overall": overall_comparison,
            "HR": hr_comparison,
            "Technical": tech_comparison,
        },
        "chart_data": chart_data,
        "feedback_themes": feedback_themes,
        "insights": insights,
    }


def get_owned_interview_details(
    session_id: int,
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
) -> Optional[dict[str, Any]]:
    """Retrieve a single saved interview and its answers after verifying ownership."""
    uid = _resolve_uid(user_id, db_path=db_path)
    if uid is None:
        return None
    return get_user_interview_details(session_id, user_id=uid, db_path=db_path)
