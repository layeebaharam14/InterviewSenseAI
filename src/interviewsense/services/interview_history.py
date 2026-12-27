"""Automatic interview history persistence service (Phase 4).

Connects the existing HR and Technical interview evaluation results to the
Phase 2 SQLite database (``src.interviewsense.database``) and Phase 3
authentication layer (``src.interviewsense.auth``).

Design guarantees:
- Reuses existing tables (``interview_sessions``, ``interview_answers``) and
  existing database CRUD functions — no second database or duplicate tables.
- Saves session + all answers atomically inside a single transaction so a
  partial failure never leaves an incorrectly completed interview record.
- Prevents duplicate records across Streamlit reruns and page refreshes using
  a thread-safe server-side idempotency map keyed by
  ``(resolved_db_path, user_id, interview_type, run_id)`` verified against DB.
- Enforces user ownership strictly using the authenticated session's user ID.
- Never invents fake scores, transcripts, or evaluation fields.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Optional, Tuple

from src.interviewsense.auth import check_record_ownership, get_current_user_id
from src.interviewsense.database import (
    DatabaseError,
    create_interview_session,
    db_connection,
    get_interview_session_by_id,
    get_interview_sessions,
    get_session_answers,
    resolve_db_path,
    save_interview_answer,
    update_interview_session,
)
from src.interviewsense.database.connection import PathLike

logger = logging.getLogger(__name__)

_SAVE_LOCK = threading.RLock()
_SAVED_RUN_MAP: dict[Tuple[str, int, str, str], int] = {}


def clear_saved_run_registry() -> None:
    """Clear the in-memory idempotency cache (intended for automated tests)."""
    with _SAVE_LOCK:
        _SAVED_RUN_MAP.clear()


def _clamp_score(value: Any) -> Optional[float]:
    """Convert numeric score to float within [0, 100], or return None."""
    if value is None or isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        return None
    return max(0.0, min(100.0, round(float(value), 2)))


def _resolve_authenticated_user_id(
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


def _lookup_existing_saved_session(
    db_key: str,
    user_id: int,
    interview_type: str,
    run_id: str,
    *,
    db_path: Optional[PathLike] = None,
) -> Optional[dict[str, Any]]:
    cache_key = (db_key, user_id, interview_type, run_id)
    with _SAVE_LOCK:
        session_id = _SAVED_RUN_MAP.get(cache_key)
    if session_id is None:
        return None

    existing = get_interview_session_by_id(
        session_id, user_id=user_id, db_path=db_path
    )
    if existing is None:
        with _SAVE_LOCK:
            _SAVED_RUN_MAP.pop(cache_key, None)
        return None
    return existing


def _record_saved_session(
    db_key: str,
    user_id: int,
    interview_type: str,
    run_id: str,
    session_id: int,
) -> None:
    with _SAVE_LOCK:
        _SAVED_RUN_MAP[(db_key, user_id, interview_type, run_id)] = session_id


# ---------------------------------------------------------------------------
# Summary & Feedback Formatters (using ONLY existing evaluation outputs)
# ---------------------------------------------------------------------------


def build_hr_feedback_summary(summary: dict[str, Any]) -> str:
    """Format existing HR interview summary data for ``interview_sessions.feedback_summary``."""
    lines: list[str] = []
    verdict = summary.get("verdict")
    if verdict:
        lines.append(f"Verdict: {verdict}")

    coverage = summary.get("coverage_status")
    total_q = summary.get("total_questions")
    if coverage:
        suffix = f" ({total_q} questions)" if total_q is not None else ""
        lines.append(f"Coverage: {coverage}{suffix}")

    conf = summary.get("confidence_score")
    nerv = summary.get("nervousness_score")
    comm = summary.get("communication_score")
    metrics = []
    if conf is not None:
        metrics.append(f"Confidence: {conf}/100")
    if nerv is not None:
        metrics.append(f"Nervousness: {nerv}/100")
    if comm is not None:
        metrics.append(f"Communication: {comm}/100")
    else:
        metrics.append("Communication: N/A (no audio)")
    lines.append("Metrics: " + " | ".join(metrics))

    score_note = summary.get("score_note")
    if score_note:
        lines.append(f"Note: {score_note}")

    strengths = summary.get("strengths") or []
    if strengths:
        lines.append("Strengths: " + "; ".join(str(s) for s in strengths))

    improvements = summary.get("improvements") or []
    if improvements:
        lines.append("Areas to Improve: " + "; ".join(str(i) for i in improvements))

    critical = summary.get("critical_issues") or []
    if critical:
        lines.append("Critical Issues: " + "; ".join(str(c) for c in critical))

    return "\n".join(lines)


def build_hr_answer_feedback(q_eval: dict[str, Any]) -> str:
    """Format existing per-question HR evaluation data for ``interview_answers.feedback``."""
    lines: list[str] = []
    audio_status = q_eval.get("audio_status", "unavailable")
    video_status = q_eval.get("video_status", "unavailable")
    lines.append(f"Audio Status: {audio_status} | Video Status: {video_status}")

    if audio_status == "transcribed":
        lines.append(
            "Speech Telemetry: "
            f"{q_eval.get('words_per_minute', 0.0)} WPM ({q_eval.get('speech_rate', 'N/A')}), "
            f"{q_eval.get('word_count', 0)} words, "
            f"{q_eval.get('filler_words', 0)} fillers, "
            f"{q_eval.get('pauses', 0)} pauses, "
            f"fluency {q_eval.get('fluency_score', 0)}/100"
        )

    if video_status in ("detected", "intermittent"):
        lines.append(
            "Visual Telemetry: "
            f"eye contact {q_eval.get('eye_contact', 'unavailable')}, "
            f"movement {q_eval.get('movement', 'unavailable')}, "
            f"posture {q_eval.get('posture', 'unavailable')}, "
            f"framing {q_eval.get('face_position', 'unavailable')}"
        )

    went_well = q_eval.get("what_went_well") or []
    if went_well:
        lines.append("What Went Well: " + "; ".join(str(item) for item in went_well))

    to_improve = q_eval.get("what_to_improve") or []
    if to_improve:
        lines.append("What to Improve: " + "; ".join(str(item) for item in to_improve))

    return "\n".join(lines)


def build_technical_feedback_summary(
    results: dict[str, Any],
    *,
    domain: Optional[str] = None,
    skills: Optional[list[str]] = None,
    difficulty: Optional[str] = None,
    combined_summary: Optional[dict[str, Any]] = None,
) -> str:
    """Format existing Technical interview results for ``interview_sessions.feedback_summary``."""
    lines: list[str] = []
    if domain:
        lines.append(f"Domain: {domain}")
    if difficulty:
        lines.append(f"Difficulty: {difficulty}")
    if skills:
        lines.append("Skills: " + ", ".join(str(s) for s in skills))

    perf = results.get("performance_level")
    if perf:
        lines.append(f"Performance Level: {perf}")

    total_q = results.get("total_questions", 0)
    answered_q = results.get("answered_questions", 0)
    unanswered_q = results.get("unanswered_questions", 0)
    lines.append(
        f"Questions: {answered_q}/{total_q} answered ({unanswered_q} unanswered)"
    )

    strongest = results.get("strongest_skill")
    weakest = results.get("weakest_skill")
    if strongest and strongest != "N/A":
        lines.append(f"Strongest Skill: {strongest}")
    if weakest and weakest != "N/A":
        lines.append(f"Weakest Skill: {weakest}")

    if isinstance(combined_summary, dict):
        for key, label in (
            ("technical_strengths", "Technical Strengths"),
            ("communication_strengths", "Communication Strengths"),
            ("technical_gaps", "Technical Gaps"),
            ("communication_improvements", "Communication Improvements"),
        ):
            items = combined_summary.get(key) or []
            if items:
                lines.append(f"{label}: " + "; ".join(str(i) for i in items))

    return "\n".join(lines)


def build_technical_answer_feedback(eval_item: dict[str, Any]) -> str:
    """Format existing per-question Technical evaluation details for ``interview_answers.feedback``."""
    lines: list[str] = []
    meta_parts = []
    if eval_item.get("domain"):
        meta_parts.append(f"Domain: {eval_item['domain']}")
    if eval_item.get("skill"):
        meta_parts.append(f"Skill: {eval_item['skill']}")
    if eval_item.get("difficulty"):
        meta_parts.append(f"Difficulty: {eval_item['difficulty']}")
    if eval_item.get("question_type"):
        meta_parts.append(f"Type: {eval_item['question_type']}")
    if meta_parts:
        lines.append(" | ".join(meta_parts))

    criteria = eval_item.get("criteria_scores") or {}
    if criteria:
        c_parts = [
            f"Correctness {criteria.get('technical_correctness', 0)}/40",
            f"Concepts {criteria.get('conceptual_understanding', 0)}/25",
            f"Relevance {criteria.get('relevance', 0)}/15",
            f"Completeness {criteria.get('completeness', 0)}/15",
            f"Explanation {criteria.get('explanation_quality', 0)}/5",
        ]
        lines.append("Criteria: " + ", ".join(c_parts))

    final_eval = eval_item.get("final_evaluation")
    if final_eval:
        lines.append(f"Evaluation: {final_eval}")

    well = eval_item.get("what_you_did_well") or []
    if well:
        lines.append("What Went Well: " + "; ".join(str(w) for w in well))

    missing = eval_item.get("missing_points") or []
    if missing:
        lines.append("Missing Points: " + "; ".join(str(m) for m in missing))

    improve = eval_item.get("areas_to_improve") or []
    if improve:
        lines.append("Areas to Improve: " + "; ".join(str(a) for a in improve))

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Atomic Save Operations (idempotent per interview run)
# ---------------------------------------------------------------------------


def save_completed_hr_interview(
    summary: dict[str, Any],
    *,
    run_id: str,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    is_complete: bool = True,
) -> Optional[dict[str, Any]]:
    """Save a completed HR interview and its per-question evaluations atomically.

    Returns the saved ``interview_sessions`` record, or ``None`` if the user is
    unauthenticated or the interview is incomplete / has no questions.
    Calling this repeatedly with the same ``run_id`` returns the existing saved
    session without creating duplicates.
    """
    if not is_complete or not isinstance(summary, dict):
        return None
    q_evals = summary.get("question_evaluations") or []
    total_q = summary.get("total_questions", len(q_evals))
    if not total_q or not q_evals:
        return None

    clean_run_id = str(run_id).strip() if run_id else ""
    if not clean_run_id:
        raise ValueError("run_id is required for idempotent interview saving.")

    uid = _resolve_authenticated_user_id(user_id, db_path=db_path)
    if uid is None:
        logger.warning("Skipped saving HR interview: no authenticated user.")
        return None

    db_key = str(resolve_db_path(db_path))

    try:
        existing = _lookup_existing_saved_session(
            db_key, uid, "HR", clean_run_id, db_path=db_path
        )
        if existing is not None:
            return existing

        overall_score = _clamp_score(summary.get("overall_score"))
        feedback_summary = build_hr_feedback_summary(summary)

        with db_connection(db_path) as conn:
            session = create_interview_session(
                uid,
                "HR",
                status="in_progress",
                conn=conn,
            )
            session_id = session["session_id"]

            for q_eval in q_evals:
                question_text = str(q_eval.get("question") or "").strip()
                if not question_text:
                    continue
                audio_status = q_eval.get("audio_status", "unavailable")
                raw_text = q_eval.get("raw_text") or ""
                submitted_answer = raw_text.strip() if audio_status == "transcribed" and raw_text.strip() else None

                # Existing HR evaluator does not assign an overall per-question score.
                save_interview_answer(
                    session_id,
                    question_text,
                    submitted_answer,
                    score=None,
                    feedback=build_hr_answer_feedback(q_eval),
                    user_id=uid,
                    conn=conn,
                )

            completed = update_interview_session(
                session_id,
                user_id=uid,
                total_score=overall_score,
                feedback_summary=feedback_summary,
                status="completed",
                conn=conn,
            )

        if completed is not None:
            _record_saved_session(db_key, uid, "HR", clean_run_id, session_id)
            logger.debug("Saved completed HR interview session_id=%s for user_id=%s.", session_id, uid)
        return completed
    except (DatabaseError, ValueError):
        logger.exception("Failed to save completed HR interview.")
        return None


def save_completed_technical_interview(
    results: dict[str, Any],
    *,
    run_id: str,
    domain: Optional[str] = None,
    skills: Optional[list[str]] = None,
    difficulty: Optional[str] = None,
    combined_summary: Optional[dict[str, Any]] = None,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
    is_complete: bool = True,
) -> Optional[dict[str, Any]]:
    """Save a completed Technical interview and its per-question evaluations atomically.

    Returns the saved ``interview_sessions`` record, or ``None`` if the user is
    unauthenticated or the interview is incomplete / has no questions.
    """
    if not is_complete or not isinstance(results, dict):
        return None
    evals = results.get("evaluations") or []
    total_q = results.get("total_questions", len(evals))
    if not total_q or not evals:
        return None

    clean_run_id = str(run_id).strip() if run_id else ""
    if not clean_run_id:
        raise ValueError("run_id is required for idempotent interview saving.")

    uid = _resolve_authenticated_user_id(user_id, db_path=db_path)
    if uid is None:
        logger.warning("Skipped saving Technical interview: no authenticated user.")
        return None

    db_key = str(resolve_db_path(db_path))

    try:
        existing = _lookup_existing_saved_session(
            db_key, uid, "Technical", clean_run_id, db_path=db_path
        )
        if existing is not None:
            return existing

        overall_score = _clamp_score(results.get("overall_score"))
        feedback_summary = build_technical_feedback_summary(
            results,
            domain=domain,
            skills=skills,
            difficulty=difficulty,
            combined_summary=combined_summary,
        )

        with db_connection(db_path) as conn:
            session = create_interview_session(
                uid,
                "Technical",
                status="in_progress",
                conn=conn,
            )
            session_id = session["session_id"]

            for eval_item in evals:
                question_text = str(eval_item.get("question") or "").strip()
                if not question_text:
                    continue
                is_unanswered = bool(eval_item.get("is_unanswered", False))
                raw_answer = eval_item.get("candidate_answer") or ""
                submitted_answer = (
                    raw_answer.strip()
                    if (not is_unanswered and raw_answer.strip())
                    else None
                )
                q_score = _clamp_score(eval_item.get("score"))

                save_interview_answer(
                    session_id,
                    question_text,
                    submitted_answer,
                    score=q_score,
                    feedback=build_technical_answer_feedback(eval_item),
                    user_id=uid,
                    conn=conn,
                )

            completed = update_interview_session(
                session_id,
                user_id=uid,
                total_score=overall_score,
                feedback_summary=feedback_summary,
                status="completed",
                conn=conn,
            )

        if completed is not None:
            _record_saved_session(db_key, uid, "Technical", clean_run_id, session_id)
            logger.debug(
                "Saved completed Technical interview session_id=%s for user_id=%s.",
                session_id,
                uid,
            )
        return completed
    except (DatabaseError, ValueError):
        logger.exception("Failed to save completed Technical interview.")
        return None


# ---------------------------------------------------------------------------
# Ownership-Enforced Retrieval Helpers
# ---------------------------------------------------------------------------


def get_user_interview_history(
    *,
    user_id: Optional[int] = None,
    interview_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: Optional[int] = None,
    db_path: Optional[PathLike] = None,
) -> list[dict[str, Any]]:
    """Return interview sessions owned strictly by the authenticated user."""
    uid = _resolve_authenticated_user_id(user_id, db_path=db_path)
    if uid is None:
        return []
    return get_interview_sessions(
        uid,
        interview_type=interview_type,
        status=status,
        limit=limit,
        db_path=db_path,
    )


def get_user_interview_details(
    session_id: int,
    *,
    user_id: Optional[int] = None,
    db_path: Optional[PathLike] = None,
) -> Optional[dict[str, Any]]:
    """Return a single interview session and its answers if owned by the user.

    Returns ``None`` if unauthenticated, missing, or owned by another user.
    """
    uid = _resolve_authenticated_user_id(user_id, db_path=db_path)
    if uid is None:
        return None

    session = get_interview_session_by_id(session_id, user_id=uid, db_path=db_path)
    if session is None or not check_record_ownership(session.get("user_id"), uid):
        return None

    answers = get_session_answers(session_id, user_id=uid, db_path=db_path)
    result = dict(session)
    result["answers"] = answers
    return result
