"""
hr_report_pdf.py — InterviewSense AI
Comprehensive Multi-Page PDF Report Generation for Mock HR Interview.
Generates structured, professional behavioral, speech, repetition, and landmark-based visual
performance reports using PyMuPDF (fitz) strictly from real session data.
"""

from datetime import datetime
from typing import Any, Dict, List

import pymupdf as fitz


def sanitize_text(text: Any) -> str:
    """
    Sanitizes text by replacing unicode characters with clean ASCII/Latin-1 equivalents
    to prevent PDF font glyph encoding errors in standard Helvetica.
    """
    if text is None:
        return ""
    text = str(text).strip()
    replacements = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "--", "\u2026": "...",
        "\u2022": "*", "\u25aa": "*", "\u25cf": "*", "\u2713": "[OK]",
        "\u2714": "[OK]", "\u2717": "[X]", "\u2718": "[X]",
        "\u2192": "->", "\u2190": "<-", "\u21d2": "=>",
        "\u26a0": "[!]", "\u00a0": " ", "\u200b": "", "\u00b7": "|",
        "\u00b0": " deg", "\u24d8": "[i]",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return "".join(c if ord(c) < 256 else " " for c in text)


def truncate_text(text: Any, max_chars: int = 400) -> str:
    """Safely truncates long text blocks for PDF display."""
    clean = sanitize_text(text)
    if len(clean) > max_chars:
        return clean[:max_chars - 3] + "..."
    return clean


def _format_rep_text(reps: Any) -> str:
    if not isinstance(reps, dict):
        return "None detected"
    parts: List[str] = []
    consec = reps.get("consecutive_repetitions") or []
    if consec:
        samples = [
            f"'{item.get('token') or item.get('phrase', '')}' x{item.get('count', 2)}"
            for item in consec[:2]
            if item.get("token") or item.get("phrase")
        ]
        if samples:
            parts.append("Back-to-back: " + ", ".join(samples))
    rep_phrases = reps.get("repeated_phrases") or {}
    if rep_phrases:
        top_p = sorted(rep_phrases.items(), key=lambda kv: -kv[1])[:2]
        parts.append("Phrases: " + ", ".join(f"'{p}' ({c}x)" for p, c in top_p))
    rep_words = reps.get("repeated_words") or {}
    if rep_words:
        top_w = sorted(rep_words.items(), key=lambda kv: -kv[1])[:3]
        parts.append("Words: " + ", ".join(f"'{w}' ({c}x)" for w, c in top_w))
    return sanitize_text(" | ".join(parts)) if parts else "None detected"


def _draw_footer(page: fitz.Page, width: int, height: int, margin_left: int, margin_right: int, border_color: tuple, muted_color: tuple) -> None:
    page.draw_line(fitz.Point(margin_left, height - 32), fitz.Point(margin_right, height - 32), color=border_color, width=0.5)
    page.insert_text(
        (margin_left, height - 20),
        "InterviewSense AI -- Mock Interview Performance & Speech Evaluation",
        fontsize=7.5,
        color=muted_color,
        fontname="helv",
    )


def _draw_continuation_header(page: fitz.Page, width: int, margin_left: int, primary: tuple, cyan: tuple, title: str) -> None:
    page.draw_rect(fitz.Rect(0, 0, width, 40), color=None, fill=primary)
    page.insert_text((margin_left, 25), title, fontsize=10, color=cyan, fontname="helv")


def _draw_bullet_section(
    page: fitz.Page,
    y: float,
    title: str,
    items: List[str],
    *,
    margin_left: int,
    margin_right: int,
    primary: tuple,
    accent: tuple,
    text_color: tuple,
    max_items: int = 5,
) -> float:
    page.insert_text((margin_left, y), title, fontsize=10, color=primary, fontname="helv")
    page.draw_line(fitz.Point(margin_left, y + 4), fitz.Point(margin_right, y + 4), color=accent, width=1.4)
    y += 14
    for raw_item in items[:max_items]:
        clean = truncate_text(raw_item, 170)
        page.draw_circle(fitz.Point(margin_left + 7, y + 5), 2.3, color=accent, fill=accent)
        page.insert_textbox(fitz.Rect(margin_left + 15, y - 1, margin_right - 6, y + 23), clean, fontsize=8.1, color=text_color)
        y += 20 if len(clean) > 95 else 15.5
    return y + 6


def generate_hr_pdf_report(session_summary: Dict[str, Any], evaluation_results: Dict[str, Any] = None) -> bytes:
    """
    Generates a structured, professional multi-page PDF performance report for a Mock HR Interview session.
    Strictly reflects real session telemetry without inventing scores or psychological claims.
    """
    summary = dict(session_summary or {})
    if evaluation_results and isinstance(evaluation_results, dict):
        for k, v in evaluation_results.items():
            if k not in summary or summary[k] is None:
                summary[k] = v

    doc = fitz.open()
    width, height = 595, 842  # A4
    margin_left = 36
    margin_right = 559
    usable_width = margin_right - margin_left

    # Palette
    COLOR_PRIMARY = (0.04, 0.07, 0.14)
    COLOR_CYAN = (0.14, 0.78, 0.96)
    COLOR_WHITE = (1.0, 1.0, 1.0)
    COLOR_GRAY_LIGHT = (0.94, 0.96, 0.98)
    COLOR_BORDER = (0.80, 0.85, 0.90)
    COLOR_TEXT = (0.10, 0.15, 0.22)
    COLOR_TEXT_MUTED = (0.38, 0.44, 0.54)
    COLOR_GREEN = (0.10, 0.65, 0.34)
    COLOR_AMBER = (0.85, 0.55, 0.06)
    COLOR_ROSE = (0.84, 0.24, 0.34)

    candidate_name = sanitize_text(summary.get("candidate_name") or "Candidate")
    timestamp = sanitize_text(summary.get("timestamp") or datetime.now().strftime("%B %d, %Y - %I:%M %p"))
    overall_score = summary.get("overall_score", 0)
    verdict = sanitize_text(summary.get("verdict", "Needs Improvement"))
    total_q = int(summary.get("total_questions", 0) or 0)
    audio_q = int(summary.get("audio_questions_evaluated", 0) or 0)
    video_q = int(summary.get("video_questions_evaluated", 0) or 0)
    answered_count = int(summary.get("answered_count", audio_q) or 0)
    unanswered_count = int(summary.get("unanswered_count", 0) or 0)
    coverage_status = sanitize_text(summary.get("coverage_status", "Evaluation Complete"))
    score_note = sanitize_text(summary.get("score_note", ""))

    conf_score = summary.get("confidence_score")
    nerv_score = summary.get("nervousness_score")
    comm_score = summary.get("communication_score")
    aq_score = summary.get("answer_quality_score")
    vis_score = summary.get("visual_indicator_score")

    if "Ready" in verdict and "Not" not in verdict:
        verdict_color = COLOR_GREEN
    elif "Improvement" in verdict:
        verdict_color = COLOR_AMBER
    else:
        verdict_color = COLOR_ROSE

    # =========================================================================
    # PAGE 1: EXECUTIVE SUMMARY, OVERVIEW & OBSERVATIONS
    # =========================================================================
    p1 = doc.new_page(width=width, height=height)
    p1.draw_rect(fitz.Rect(0, 0, width, 80), color=None, fill=COLOR_PRIMARY)
    p1.insert_text((margin_left, 31), "INTERVIEWSENSE AI", fontsize=15, color=COLOR_CYAN, fontname="helv")
    p1.insert_text((margin_left, 50), "Mock HR Interview Performance & Speech Analytics Report", fontsize=11, color=COLOR_WHITE, fontname="helv")
    p1.insert_text((margin_left, 67), f"Candidate: {candidate_name}  |  Session Date: {timestamp}", fontsize=8.3, color=(0.72, 0.82, 0.92), fontname="helv")
    p1.insert_text((width - 146, 48), "STATUS: COMPLETED", fontsize=9, color=(0.30, 0.87, 0.50), fontname="helv")

    y = 95

    # Overall Score Box
    score_box_h = 84
    p1.draw_rect(fitz.Rect(margin_left, y, margin_right, y + score_box_h), color=COLOR_BORDER, fill=COLOR_GRAY_LIGHT, width=1)
    p1.insert_text((margin_left + 16, y + 22), "FINAL INTERVIEW VERDICT", fontsize=8.8, color=COLOR_TEXT_MUTED, fontname="helv")
    p1.insert_text((margin_left + 16, y + 62), f"{overall_score}", fontsize=35, color=COLOR_PRIMARY, fontname="helv")
    p1.insert_text((margin_left + 72, y + 55), "/ 100", fontsize=13, color=COLOR_TEXT_MUTED, fontname="helv")

    verdict_badge_w = 182
    p1.draw_rect(fitz.Rect(margin_left + 135, y + 22, margin_left + 135 + verdict_badge_w, y + 54), color=None, fill=COLOR_PRIMARY)
    p1.insert_text((margin_left + 146, y + 42), f"Verdict: {verdict}", fontsize=10.5, color=verdict_color, fontname="helv")

    p1.insert_text((margin_left + 332, y + 24), f"Questions: {total_q} total ({answered_count} answered, {unanswered_count} silent)", fontsize=8.0, color=COLOR_TEXT, fontname="helv")
    p1.insert_text((margin_left + 332, y + 41), f"Coverage: {truncate_text(coverage_status, 34)}", fontsize=8.0, color=COLOR_TEXT, fontname="helv")
    note_line = f"Note: {truncate_text(score_note, 36)}" if score_note else f"Audio: {audio_q}/{total_q}  |  Video: {video_q}/{total_q}"
    p1.insert_text((margin_left + 332, y + 58), note_line, fontsize=7.8, color=COLOR_AMBER if score_note else COLOR_TEXT_MUTED, fontname="helv")

    y += score_box_h + 16

    # Performance Overview Cards (4 cards)
    p1.insert_text((margin_left, y), "PERFORMANCE OVERVIEW", fontsize=10.2, color=COLOR_PRIMARY, fontname="helv")
    p1.draw_line(fitz.Point(margin_left, y + 4), fitz.Point(margin_right, y + 4), color=COLOR_CYAN, width=1.4)
    y += 14

    comm_val = f"{comm_score}%" if (comm_score is not None and audio_q > 0) else "N/A"
    aq_val = f"{aq_score}%" if aq_score is not None else "N/A"
    vis_val = f"{vis_score}%" if vis_score is not None else "N/A"
    conf_sub = f"Presence {conf_score}/100" if conf_score is not None else "Landmark estimates"
    nerv_sub = f"Nervousness idx {nerv_score}/100" if nerv_score is not None else ""

    overview_cards = [
        ("Communication", comm_val, f"{audio_q}/{total_q} audio eval."),
        ("Answer Quality", aq_val, "Relevance & detail"),
        ("Visual Indicators", vis_val, conf_sub),
        ("Overall Score", f"{overall_score}%", nerv_sub or "Session composite"),
    ]
    card_w = usable_width / 4
    for idx, (m_title, m_val, m_desc) in enumerate(overview_cards):
        cx = margin_left + idx * card_w
        p1.draw_rect(fitz.Rect(cx, y, cx + card_w - 6, y + 54), color=COLOR_BORDER, fill=COLOR_WHITE, width=0.8)
        p1.insert_text((cx + 8, y + 14), m_title, fontsize=7.8, color=COLOR_TEXT_MUTED, fontname="helv")
        p1.insert_text((cx + 8, y + 33), m_val, fontsize=13.5, color=COLOR_PRIMARY, fontname="helv")
        p1.insert_text((cx + 8, y + 46), truncate_text(m_desc, 26), fontsize=6.8, color=COLOR_CYAN, fontname="helv")

    y += 70

    # Key Strengths
    strengths = summary.get("strengths") or ["Completed simulated interview session with available telemetry."]
    y = _draw_bullet_section(
        p1, y, "KEY STRENGTHS", strengths,
        margin_left=margin_left, margin_right=margin_right,
        primary=COLOR_PRIMARY, accent=COLOR_GREEN, text_color=COLOR_TEXT, max_items=5,
    )

    # Areas to Improve
    improvements = summary.get("improvements") or ["Continue refining concise, structured interview responses."]
    y = _draw_bullet_section(
        p1, y, "AREAS TO IMPROVE", improvements,
        margin_left=margin_left, margin_right=margin_right,
        primary=COLOR_PRIMARY, accent=COLOR_AMBER, text_color=COLOR_TEXT, max_items=5,
    )

    # Factual Observations + Critical Issues
    observations = list(summary.get("observations") or [])
    for crit in summary.get("critical_issues") or []:
        if crit not in observations:
            observations.append(crit)
    if observations:
        y = _draw_bullet_section(
            p1, y, "OBSERVATIONS (SPEECH, REPETITION & VISUAL)", observations,
            margin_left=margin_left, margin_right=margin_right,
            primary=COLOR_PRIMARY, accent=COLOR_ROSE, text_color=COLOR_TEXT, max_items=5,
        )

    # Repeated Words / Phrases Summary Strip (if any detected)
    rep_phrases_agg = summary.get("repeated_phrases_summary") or {}
    rep_words_agg = summary.get("repeated_words_summary") or {}
    consec_total = int(summary.get("consecutive_repetitions_total", 0) or 0)
    if (rep_phrases_agg or rep_words_agg or consec_total > 0) and y < height - 110:
        p1.draw_rect(fitz.Rect(margin_left, y, margin_right, y + 36), color=COLOR_AMBER, fill=(0.99, 0.97, 0.90), width=0.8)
        rep_bits = []
        if consec_total > 0:
            rep_bits.append(f"Back-to-back repeats: {consec_total}")
        if rep_phrases_agg:
            top_p = sorted(rep_phrases_agg.items(), key=lambda kv: -kv[1])[:3]
            rep_bits.append("Phrases: " + ", ".join(f"'{p}' ({c}x)" for p, c in top_p))
        if rep_words_agg:
            top_w = sorted(rep_words_agg.items(), key=lambda kv: -kv[1])[:4]
            rep_bits.append("Words: " + ", ".join(f"'{w}' ({c}x)" for w, c in top_w))
        p1.insert_text((margin_left + 10, y + 14), "REPEATED WORDS & PHRASES SUMMARY", fontsize=7.6, color=COLOR_AMBER, fontname="helv")
        p1.insert_text((margin_left + 10, y + 27), truncate_text(" | ".join(rep_bits), 115), fontsize=7.3, color=COLOR_TEXT, fontname="helv")

    _draw_footer(p1, width, height, margin_left, margin_right, COLOR_BORDER, COLOR_TEXT_MUTED)

    # =========================================================================
    # PAGE 2+: QUESTION-BY-QUESTION BREAKDOWN
    # =========================================================================
    question_evals = summary.get("question_evaluations") or []
    if question_evals:
        p_curr = doc.new_page(width=width, height=height)
        _draw_continuation_header(
            p_curr, width, margin_left, COLOR_PRIMARY, COLOR_CYAN,
            "INTERVIEWSENSE AI -- QUESTION-BY-QUESTION EVALUATION",
        )
        yq = 54

        for q_idx, q_data in enumerate(question_evals):
            q_text = sanitize_text(q_data.get("question", f"Question {q_idx + 1}"))
            a_status = str(q_data.get("audio_status", "unavailable"))
            v_status = str(q_data.get("video_status", "unavailable"))
            transcript = sanitize_text(q_data.get("transcript") or "[No response recorded]")
            badge_label = "Answered" if a_status == "transcribed" else ("Unanswered" if a_status == "silent" else "Audio Unavailable")
            badge_color = COLOR_GREEN if a_status == "transcribed" else (COLOR_AMBER if a_status == "silent" else COLOR_ROSE)

            words = int(q_data.get("word_count", 0) or 0)
            wpm = q_data.get("words_per_minute", 0.0)
            rate = sanitize_text(q_data.get("speech_rate", "--"))
            fillers = int(q_data.get("filler_words", 0) or 0)
            pauses = int(q_data.get("pauses", 0) or 0)
            fluency = int(round(float(q_data.get("fluency_score", 0) or 0)))
            duration_s = int(round(float(q_data.get("duration_seconds", 0) or 0)))
            rep_line = _format_rep_text(q_data.get("repetitions"))
            aq_q = q_data.get("answer_quality_score")

            # Real visual multi-frame telemetry
            total_frames = int(q_data.get("total_frames", 0) or 0)
            face_frames = int(q_data.get("face_frames", 0) or 0)
            face_vis = q_data.get("face_presence_pct")
            cam_facing = q_data.get("approx_camera_facing_pct")
            mov_lvl = sanitize_text(q_data.get("movement_level") or q_data.get("movement") or "Unavailable")
            posture = sanitize_text(q_data.get("posture") or "Unavailable")
            tilt = q_data.get("shoulder_tilt_deg")
            if tilt is not None:
                posture = f"{posture} ({tilt:.1f} deg tilt)"

            well_bullets = [sanitize_text(w) for w in (q_data.get("what_went_well") or [])[:2]]
            imp_bullets = [sanitize_text(imp) for imp in (q_data.get("what_to_improve") or [])[:2]]

            trans_preview = truncate_text(transcript, 360)
            trans_lines = max(1, (len(trans_preview) // 82) + 1)
            ans_box_h = max(26, trans_lines * 11.5 + 10)
            card_h = 84 + ans_box_h + (len(well_bullets) * 13.5) + (len(imp_bullets) * 13.5) + 8

            if yq + card_h > height - 56:
                _draw_footer(p_curr, width, height, margin_left, margin_right, COLOR_BORDER, COLOR_TEXT_MUTED)
                p_curr = doc.new_page(width=width, height=height)
                _draw_continuation_header(
                    p_curr, width, margin_left, COLOR_PRIMARY, COLOR_CYAN,
                    "INTERVIEWSENSE AI -- QUESTION-BY-QUESTION EVALUATION",
                )
                yq = 54

            # Card Frame & Header
            p_curr.draw_rect(fitz.Rect(margin_left, yq, margin_right, yq + card_h), color=COLOR_BORDER, fill=COLOR_WHITE, width=0.8)
            p_curr.draw_rect(fitz.Rect(margin_left, yq, margin_right, yq + 22), color=None, fill=COLOR_GRAY_LIGHT)
            p_curr.insert_text((margin_left + 9, yq + 14.5), f"Q{q_idx + 1}. {truncate_text(q_text, 70)}", fontsize=8.8, color=COLOR_PRIMARY, fontname="helv")
            p_curr.insert_text((margin_right - 88, yq + 14.5), f"[{badge_label}]", fontsize=7.5, color=badge_color, fontname="helv")

            # Audio line
            if a_status == "transcribed":
                aq_part = f" | Quality est: {aq_q}%" if aq_q is not None else ""
                speech_line = (
                    f"Audio: {wpm} WPM ({rate}) | {words} words | {duration_s}s | "
                    f"Fillers: {fillers} | Pauses: {pauses} | Fluency: {fluency}%{aq_part}"
                )
            elif a_status == "silent":
                speech_line = "Audio: No speech detected (silence recorded)"
            else:
                speech_line = "Audio: Unavailable (microphone or transcription error)"
            p_curr.insert_text((margin_left + 9, yq + 33), truncate_text(speech_line, 114), fontsize=7.0, color=COLOR_TEXT, fontname="helv")

            # Repetitions line
            rep_color = COLOR_AMBER if rep_line != "None detected" else COLOR_TEXT_MUTED
            p_curr.insert_text((margin_left + 9, yq + 44), truncate_text(f"Repetitions: {rep_line}", 114), fontsize=6.9, color=rep_color, fontname="helv")

            # Visual line (real multi-frame stats)
            if v_status in ("detected", "intermittent"):
                fv_txt = f"{face_vis:.0f}%" if face_vis is not None else "N/A"
                cf_txt = f"{cam_facing:.0f}%" if cam_facing is not None else "N/A"
                frame_txt = f" ({face_frames}/{total_frames} frames)" if total_frames > 0 else ""
                vis_line = f"Visual: Face {fv_txt}{frame_txt} | Camera-facing {cf_txt} | Head {mov_lvl} | Posture: {posture}"
            else:
                vis_line = "Visual: Face not detected in captured frames"
            p_curr.insert_text((margin_left + 9, yq + 55), truncate_text(vis_line, 114), fontsize=6.9, color=COLOR_TEXT_MUTED, fontname="helv")

            # Transcript box
            ans_y = yq + 61
            p_curr.draw_rect(fitz.Rect(margin_left + 9, ans_y, margin_right - 9, ans_y + ans_box_h), color=COLOR_BORDER, fill=(0.97, 0.98, 0.99), width=0.5)
            ans_full = f'Response: "{trans_preview}"' if a_status == "transcribed" else f"Status: {trans_preview}"
            p_curr.insert_textbox(fitz.Rect(margin_left + 13, ans_y + 3, margin_right - 13, ans_y + ans_box_h - 3), ans_full, fontsize=7.3, color=COLOR_TEXT)

            by = ans_y + ans_box_h + 12
            for w in well_bullets:
                p_curr.insert_text((margin_left + 10, by), truncate_text(f"[OK] Went well: {w}", 108), fontsize=7.1, color=COLOR_GREEN, fontname="helv")
                by += 13.5
            for imp in imp_bullets:
                p_curr.insert_text((margin_left + 10, by), truncate_text(f"-> Improve: {imp}", 108), fontsize=7.1, color=COLOR_AMBER, fontname="helv")
                by += 13.5

            yq += card_h + 10

        # Evaluation Limitations & Methodology Box
        lim_items = summary.get("limitations") or [
            "Audio analysis evaluates transcribed speech (WPM, word count, fillers, repetitions, estimated pauses).",
            "Visual analysis uses OpenCV/MediaPipe landmark estimates across sampled frames.",
            "This tool does NOT determine emotions, honesty, confidence, or nervousness as psychological facts.",
            "Results are intended strictly for practice and self-improvement.",
        ]
        lim_h = 26 + len(lim_items) * 14
        if yq + lim_h + 24 > height - 56:
            _draw_footer(p_curr, width, height, margin_left, margin_right, COLOR_BORDER, COLOR_TEXT_MUTED)
            p_curr = doc.new_page(width=width, height=height)
            _draw_continuation_header(
                p_curr, width, margin_left, COLOR_PRIMARY, COLOR_CYAN,
                "INTERVIEWSENSE AI -- METHODOLOGY & LIMITATIONS",
            )
            yq = 54

        p_curr.insert_text((margin_left, yq + 10), "EVALUATION LIMITATIONS & METHODOLOGY", fontsize=9.4, color=COLOR_PRIMARY, fontname="helv")
        p_curr.draw_line(fitz.Point(margin_left, yq + 14), fitz.Point(margin_right, yq + 14), color=COLOR_CYAN, width=1.2)
        yq += 20
        p_curr.draw_rect(fitz.Rect(margin_left, yq, margin_right, yq + lim_h), color=COLOR_BORDER, fill=COLOR_GRAY_LIGHT, width=0.8)
        ly = yq + 14
        for lim in lim_items:
            p_curr.insert_text((margin_left + 9, ly), truncate_text(f"* {lim}", 118), fontsize=6.9, color=COLOR_TEXT_MUTED, fontname="helv")
            ly += 13.5

        _draw_footer(p_curr, width, height, margin_left, margin_right, COLOR_BORDER, COLOR_TEXT_MUTED)

    # Stamp Page X of Y across all pages
    total_pages = doc.page_count
    for p_num in range(total_pages):
        doc[p_num].insert_text(
            (margin_right - 66, height - 20),
            f"Page {p_num + 1} of {total_pages}",
            fontsize=7.5,
            color=COLOR_TEXT_MUTED,
            fontname="helv",
        )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
