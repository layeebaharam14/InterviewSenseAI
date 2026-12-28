import re
from datetime import datetime
from src.interviewsense.core.scoring import calculate_scores
from src.interviewsense.analysis.audio_analysis import detect_repetitions

_QUESTION_INTENT_CUES = (
    (("tell me about yourself", "introduce yourself"), (
        "background", "student", "degree", "graduate", "experience", "project",
        "skill", "python", "java", "sql", "role", "career", "interest", "goal", "study",
    )),
    (("strength",), (
        "strength", "strong", "good at", "excel", "skill", "problem", "team",
        "adapt", "learn", "communicate", "detail", "analytical", "organized", "consistent",
    )),
    (("weakness",), (
        "weakness", "improve", "working on", "struggle", "learning", "better",
        "practice", "feedback", "balance", "time", "perfection", "delegat", "step",
    )),
    (("challenge", "difficult", "obstacle", "problem"), (
        "challenge", "problem", "issue", "solved", "resolved", "handled", "fixed",
        "action", "approach", "result", "learned", "deadline", "worked", "faced",
    )),
    (("team", "collaborat", "group"), (
        "team", "collaborat", "together", "group", "member", "role", "support",
        "communicat", "share", "helped", "coordinate", "conflict", "result", "goal",
    )),
    (("hire you", "why should we hire"), (
        "value", "contribute", "skill", "experience", "project", "role", "fit",
        "learn", "bring", "deliver", "help", "company", "team", "dedicated", "quick",
    )),
    (("5 years", "five years", "future", "career goal"), (
        "goal", "grow", "learn", "senior", "lead", "role", "contribute", "career",
        "skill", "responsibility", "impact", "develop", "mentor", "advance",
    )),
    (("failure", "mistake", "failed"), (
        "fail", "mistake", "wrong", "missed", "learned", "lesson", "improved",
        "changed", "next time", "responsibility", "feedback", "reflect", "fixed",
    )),
    (("pressure", "deadline", "stress"), (
        "pressure", "deadline", "priorit", "plan", "calm", "focus", "schedule",
        "manage", "break down", "checklist", "communicat", "delivered", "time",
    )),
    (("leadership", "lead"), (
        "led", "lead", "guide", "organize", "delegat", "motivat", "coordinate",
        "decision", "mentor", "team", "project", "responsible", "outcome", "result",
    )),
    (("interested in this role", "why this role", "why this company"), (
        "interest", "role", "company", "mission", "opportunity", "align", "skill",
        "learn", "contribute", "impact", "grow", "passion", "team", "excited",
    )),
)

_EXAMPLE_MARKERS = (
    "for example", "for instance", "specifically", "such as", "one time",
    "in my project", "during my", "last year", "when i", "at university",
    "in college", "internship", "built", "created", "developed", "implemented",
    "designed", "organized", "managed", "led", "worked on",
)

_OUTCOME_MARKERS = (
    "result", "outcome", "improved", "increased", "reduced", "achieved",
    "completed", "delivered", "learned", "helped", "succeeded", "solved",
    "resolved", "faster", "better", "saved", "earned", "gained",
)

_STRUCTURE_MARKERS = (
    "first", "second", "finally", "additionally", "because", "therefore",
    "however", "for example", "in addition", "as a result", "overall", "then",
)


def _evaluate_hr_answer_content(question_text: str, raw_text: str, word_count: int, duration_s: float) -> dict:
    """
    Evaluate observable content signals of an HR response against its question.

    This is a transparent heuristic based strictly on the actual transcript text
    (topic cues, specificity, examples, outcomes, structure, and length).
    It does NOT claim semantic/AI grading or judge truthfulness.
    """
    q_lower = str(question_text or "").lower()
    a_lower = str(raw_text or "").lower().strip()

    if not a_lower or word_count == 0 or a_lower == "no speech detected.":
        return {
            "answer_quality_score": None,
            "relevance_level": "Not answered",
            "completeness_level": "Unanswered",
            "has_example": False,
            "has_outcome": False,
            "has_structure": False,
            "matched_cues": [],
            "strengths": [],
            "improvements": ["No spoken answer was recorded for this question. Provide a clear, structured response."],
        }

    # Match question-specific intent cues
    intent_cues = ()
    for triggers, cues in _QUESTION_INTENT_CUES:
        if any(trig in q_lower for trig in triggers):
            intent_cues = cues
            break

    if not intent_cues:
        # Fallback: non-trivial words from the question itself
        q_words = [
            w for w in re.findall(r"[a-z]{4,}", q_lower)
            if w not in {"what", "your", "that", "this", "with", "about", "would", "could", "describe", "tell", "have"}
        ]
        intent_cues = tuple(dict.fromkeys(q_words))

    matched_cues = [c for c in intent_cues if c in a_lower]
    cue_ratio = min(1.0, len(matched_cues) / max(1, min(3, len(intent_cues)))) if intent_cues else 0.5

    has_example = any(m in a_lower for m in _EXAMPLE_MARKERS) or bool(re.search(r"\b\d+%?\b", a_lower))
    has_outcome = any(m in a_lower for m in _OUTCOME_MARKERS)
    has_structure = sum(1 for m in _STRUCTURE_MARKERS if m in a_lower) >= 1

    # Relevance score (0–35)
    rel_score = round(cue_ratio * 35)
    if rel_score >= 24:
        relevance_level = "On-topic"
    elif rel_score >= 12:
        relevance_level = "Partially relevant"
    else:
        relevance_level = "Limited topic match"

    # Completeness & length score (0–30)
    if word_count >= 45:
        comp_score = 30
        completeness_level = "Thorough"
    elif word_count >= 25:
        comp_score = 24
        completeness_level = "Adequate"
    elif word_count >= 12:
        comp_score = 16
        completeness_level = "Brief"
    elif word_count >= 5:
        comp_score = 9
        completeness_level = "Very brief"
    else:
        comp_score = 3
        completeness_level = "Incomplete"

    # Specificity & structure score (0–35)
    spec_score = 8 if word_count >= 10 else 0
    if has_example:
        spec_score += 12
    if has_outcome:
        spec_score += 10
    if has_structure:
        spec_score += 5
    spec_score = min(35, spec_score)

    answer_quality_score = max(0, min(100, int(rel_score + comp_score + spec_score)))

    strengths = []
    improvements = []

    if relevance_level == "On-topic":
        cue_sample = ", ".join(f"'{c}'" for c in matched_cues[:3])
        strengths.append(f"Response directly addresses the prompt (covered relevant themes: {cue_sample}).")
    elif relevance_level == "Partially relevant":
        improvements.append("Tie your answer more directly back to what the question asks before adding extra details.")
    else:
        improvements.append("The transcript shows limited keyword overlap with this specific question. Focus directly on the core prompt.")

    if has_example:
        strengths.append("Included concrete context or specific experience to support the answer.")
    else:
        improvements.append("Add a brief real-world example (project, team task, or course experience) to make your answer more convincing.")

    if has_outcome:
        strengths.append("Highlighted an outcome, lesson learned, or practical result.")
    elif word_count >= 15 and any(k in q_lower for k in ("challenge", "failure", "team", "leadership", "strength", "hire")):
        improvements.append("State the clear outcome or impact of your actions (e.g., what improved or what you learned).")

    if has_structure and word_count >= 25:
        strengths.append("Used clear transition cues that help organize the response logically.")
    elif completeness_level in ("Incomplete", "Very brief", "Brief"):
        improvements.append(
            f"Response was {completeness_level.lower()} ({word_count} words). "
            "Aim for a concise 3-part answer (context → action → result)."
        )

    return {
        "answer_quality_score": answer_quality_score,
        "relevance_level": relevance_level,
        "completeness_level": completeness_level,
        "has_example": has_example,
        "has_outcome": has_outcome,
        "has_structure": has_structure,
        "matched_cues": matched_cues[:6],
        "strengths": strengths,
        "improvements": improvements,
    }


def generate_feedback(scores):
    """
    Generates positive, improvement, and negative feedback points, along with a final verdict.
    Preserves backward compatibility with existing callers and tests.
    """
    conf = scores["confidence"]
    nerv = scores["nervousness"]
    comm = scores["communication"]

    audio_q = scores.get("audio_questions_evaluated", -1)
    video_q = scores.get("video_questions_evaluated", -1)

    positive = []
    improvement = []
    negative = []

    # Confidence / visual engagement feedback
    if video_q == 0:
        improvement.append(
            "Visual indicators could not be evaluated reliably — face was not detected in captured frames. "
            "Check camera angle and lighting before retaking."
        )
    elif conf >= 80:
        positive.append("Your visual indicators remained steady across the interview (consistent framing and camera-facing orientation).")
    elif conf >= 60:
        improvement.append(
            "Visual indicators showed moderate consistency. Try keeping your face centered and facing the camera more steadily."
        )
    elif conf >= 40:
        improvement.append(
            "Face visibility or camera-facing orientation varied across answers. Practising framing in front of your webcam can help."
        )
    else:
        negative.append(
            "Limited face visibility or frequent off-camera orientation was observed across multiple questions."
        )

    # Movement / composure indicators
    if nerv <= 20:
        positive.append("Observable head and framing movement remained low and steady throughout most answers.")
    elif nerv <= 45:
        improvement.append(
            "Some head movement or framing shifts were detected. Staying comfortably settled can improve on-camera consistency."
        )
    else:
        negative.append(
            "Frequent head/framing movement or limited visibility was recorded during several answers."
        )

    # Communication feedback
    if audio_q == 0:
        improvement.append(
            "Communication could not be evaluated — no audio was successfully captured. "
            "Check microphone permissions and connectivity before retaking."
        )
    elif audio_q > 0 and comm >= 80:
        positive.append(
            f"Clear speaking pace and controlled filler-word usage across {audio_q} evaluated answer(s)."
        )
    elif audio_q > 0 and comm >= 55:
        improvement.append(
            "Communication was acceptable but can be improved. Reduce filler words "
            "(e.g., 'um', 'uh', 'basically') and keep a measured speaking pace."
        )
    elif audio_q > 0 and comm < 55:
        negative.append(
            "Communication showed notable weaknesses: low word count, frequent pauses, "
            "or high filler-word usage in several answers."
        )
    else:
        if comm >= 80:
            positive.append("Good communication clarity and fluency.")
        elif comm >= 50:
            improvement.append("Try reducing pauses and filler words.")
        else:
            negative.append("Too many pauses and filler words observed.")

    if not positive:
        positive.append("Interview completed — keep practising to build on your performance.")
    if not improvement:
        improvement.append("Continue refining your answers with structured examples (STAR method).")

    if audio_q == 0:
        avg_score = (conf + (100 - nerv)) / 2
        score_note = "Communication dimension excluded (audio unavailable)."
    else:
        avg_score = (conf + (100 - nerv) + comm) / 3
        score_note = ""

    if avg_score >= 80:
        verdict = "Ready for Interview"
        verdict_class = "verdict-Ready"
    elif avg_score >= 55:
        verdict = "Needs Improvement"
        verdict_class = "verdict-Improve"
    else:
        verdict = "Not Ready"
        verdict_class = "verdict-NotReady"

    return {
        "positive": positive,
        "improvement": improvement,
        "negative": negative,
        "verdict": verdict,
        "verdict_class": verdict_class,
        "overall_score": int(avg_score),
        "score_note": score_note,
    }


def evaluate_mock_question(question_text: str, video_res: dict = None, audio_res: dict = None) -> dict:
    """
    Evaluates an individual Mock HR interview question using actual transcript,
    speech/audio metrics (including repeated-word detection), and aggregated
    multi-frame visual indicators (phase3_summary when present).
    """
    if video_res is None:
        video_res = {}
    if audio_res is None:
        audio_res = {}

    audio_avail = audio_res.get("audio_available", True)
    meaningful = audio_res.get("meaningful", True)
    raw_text = str(audio_res.get("transcribed_text", "") or "")
    wpm = float(audio_res.get("words_per_minute", 0.0) or 0.0)
    words = int(audio_res.get("word_count", 0) or 0)
    rate = audio_res.get("speech_rate", "—")
    duration_s = float(audio_res.get("duration_seconds", 0.0) or 0.0)
    length_status = audio_res.get("answer_length_status", "unknown")
    fillers = int(audio_res.get("filler_words", 0) or 0)
    filler_details = audio_res.get("filler_details", {}) or {}
    pauses = int(audio_res.get("pauses", 0) or 0)
    fluency = int(audio_res.get("fluency_score", 0) or 0)

    # Compute repetitions if not already attached (backward-compatible with legacy results)
    repetitions = audio_res.get("repetitions")
    if not isinstance(repetitions, dict):
        repetitions = detect_repetitions(raw_text if audio_avail and raw_text != "No speech detected." else "")
    audio_feedback = audio_res.get("audio_feedback") or []

    # Video & Phase 3 multi-frame metrics
    phase3 = video_res.get("phase3_summary") or {}
    hp_sum = phase3.get("head_pose_summary") or {}
    gaze_sum = phase3.get("gaze_summary") or {}
    posture_sum = phase3.get("posture_summary") or {}

    face_detected = bool(video_res.get("face_detected", False))
    multiple_face_occurrences = int(phase3.get("multiple_face_occurrences", 0) or 0)
    total_frames = int(video_res.get("total_frames", phase3.get("total_frames", 0)) or 0)
    face_frames = int(video_res.get("face_frames", phase3.get("face_frames", 0)) or 0)
    face_presence_pct = float(video_res.get("face_presence_pct", phase3.get("face_visibility_pct", 0.0)) or 0.0)
    face_centering_pct = phase3.get("face_centering_pct") if phase3 else None
    camera_facing_pct = gaze_sum.get("approx_camera_facing_pct") if face_frames > 0 and gaze_sum else None
    forward_facing_pct = hp_sum.get("forward_facing_pct") if face_frames > 0 and hp_sum else None
    yaw_std = hp_sum.get("yaw_std") if hp_sum else None
    movement_level = hp_sum.get("movement_level") or "Unavailable"
    upper_body_visible = bool(posture_sum.get("upper_body_visible", False))
    shoulder_tilt = posture_sum.get("average_shoulder_tilt_deg")

    eye_contact = video_res.get("eye_contact", "unavailable")
    movement = video_res.get("movement", "unavailable")
    face_pos = video_res.get("face_position", "unavailable")
    gaze_dir = video_res.get("gaze_direction", gaze_sum.get("dominant_direction", "unavailable"))
    posture = video_res.get("posture", posture_sum.get("dominant_posture", "unavailable"))

    # Audio status
    if not audio_avail:
        audio_status = "unavailable"
        transcript_display = "[Audio Unavailable — hardware or speech recognition service error]"
    elif not raw_text.strip() or raw_text == "No speech detected." or (not meaningful and words == 0):
        audio_status = "silent"
        transcript_display = "[No speech detected — unanswered]"
    else:
        audio_status = "transcribed"
        transcript_display = raw_text

    # Video status
    if face_detected:
        video_status = "detected"
    elif face_presence_pct > 0:
        video_status = "intermittent"
    else:
        video_status = "unavailable"

    # Content evaluation (only when transcribed)
    content_eval = _evaluate_hr_answer_content(
        question_text,
        raw_text if audio_status == "transcribed" else "",
        words if audio_status == "transcribed" else 0,
        duration_s,
    )

    what_went_well = []
    what_to_improve = []
    observations = []

    # --- Content-based feedback (specific per question!) ---
    if audio_status == "transcribed":
        what_went_well.extend(content_eval["strengths"])
        what_to_improve.extend(content_eval["improvements"])

    # --- Speech / Audio feedback ---
    if audio_status == "transcribed":
        if rate == "Well-paced":
            what_went_well.append(f"Speaking pace was well-paced ({wpm} WPM).")
        elif rate == "Fast":
            what_to_improve.append(f"Fast delivery pace ({wpm} WPM). Slow down slightly for clearer articulation.")
        elif rate == "Slow" and words > 0:
            what_to_improve.append(f"Slow delivery pace ({wpm} WPM). Aim for a steadier conversational rhythm (110-150 WPM).")

        if fillers == 0:
            what_went_well.append("Clean delivery with zero common filler words detected.")
        elif fillers <= 2:
            what_went_well.append(f"Low filler-word usage ({fillers} detected).")
        else:
            filler_items = [f"'{f}' ({c})" for f, c in list(filler_details.items())[:3] if c > 0]
            filler_text = f" ({', '.join(filler_items)})" if filler_items else ""
            what_to_improve.append(
                f"Reduce filler words: {fillers} detected{filler_text}. Pause silently instead of using fillers."
            )

        if pauses > 2:
            what_to_improve.append(
                f"Estimated {pauses} noticeable pause(s) based on word count over recording duration. Outline key points briefly before speaking."
            )
        elif pauses == 0 and meaningful:
            observations.append("No extended pauses estimated from transcript timing.")

        for rep_msg in repetitions.get("feedback", []):
            what_to_improve.append(rep_msg)
            observations.append(rep_msg)

        if fluency >= 85 and not repetitions.get("feedback") and fillers <= 1:
            what_went_well.append(f"Strong verbal fluency indicator ({fluency}/100).")
    elif audio_status == "silent":
        what_to_improve.append("Unanswered: No speech was recorded. Ensure your microphone is unmuted and answer the question clearly.")
        observations.append("No spoken response detected during this question window.")
    else:
        what_to_improve.append("Audio unavailable: verify microphone hardware, permissions, and internet connectivity.")
        observations.append("Speech analysis was unavailable due to a capture or transcription error.")

    # --- Visual observations (strictly landmark-based, no psychological claims!) ---
    if video_status == "detected":
        if face_presence_pct >= 85.0:
            what_went_well.append(f"Face remained visible across {face_presence_pct:.0f}% of captured frames.")
        elif face_presence_pct < 70.0:
            observations.append(f"Face visibility was {face_presence_pct:.0f}% ({face_frames}/{total_frames} frames); stay inside the camera frame.")

        if camera_facing_pct is not None:
            if camera_facing_pct >= 70.0:
                what_went_well.append(f"Approximate forward gaze/head orientation observed in {camera_facing_pct:.0f}% of face frames.")
            elif camera_facing_pct < 50.0:
                what_to_improve.append(f"Gaze deviations detected (camera-facing estimate: {camera_facing_pct:.0f}%). Look toward the webcam lens more steadily.")
            observations.append(f"Landmark-estimated camera-facing gaze: {camera_facing_pct:.0f}% ({gaze_dir}).")
        elif eye_contact == "poor":
            what_to_improve.append("Gaze appeared off-camera frequently. Try looking directly toward the webcam.")

        if movement_level in ("Low / Stable", "Moderate / Natural"):
            observations.append(f"Head positioning remained {movement_level.lower()} across captured frames.")
        elif movement_level == "High / Active" or movement == "high":
            observations.append("Frequent head movement or framing shifts detected across the response.")
            what_to_improve.append("Keep your head position steadier while speaking to minimize visual distraction.")

        if upper_body_visible:
            observations.append(
                f"Observed shoulder alignment: {posture}"
                + (f" (avg tilt: {shoulder_tilt}°)." if shoulder_tilt is not None else ".")
            )
            if posture in ("Upright and well-aligned", "Upright", "Neutral"):
                what_went_well.append("Upper-body posture appeared upright and well-aligned.")
        elif total_frames > 0:
            observations.append("Upper body was not sufficiently visible for posture estimation.")

        if face_pos == "off-center":
            what_to_improve.append("Face was off-center in the frame. Adjust your camera or seating so you stay centered.")
    elif video_status == "intermittent":
        what_to_improve.append(
            f"Face visibility was intermittent ({face_presence_pct:.0f}% of frames). Stay centered in view throughout the answer."
        )
        observations.append(f"Face detected intermittently ({face_frames}/{total_frames} frames).")
    else:
        what_to_improve.append("Face was not detected: check camera connection, lens cover, and lighting.")
        observations.append("No face detected in captured frames for this question.")

    if multiple_face_occurrences > 0:
        observations.append(
            f"Multiple faces were detected in {multiple_face_occurrences} captured frame(s)."
        )

    if total_frames > 0 and total_frames < 5:
        observations.append(f"Limited visual sample ({total_frames} frame(s)); visual estimates may be less reliable.")

    # Never fabricate positive feedback for completely unanswered/unavailable questions
    if not what_went_well:
        if audio_status == "silent" and video_status == "unavailable":
            what_went_well.append("No scorable speech or visual evidence was recorded for this prompt.")
        elif audio_status == "silent":
            what_went_well.append("Camera remained active during the question window (no spoken answer recorded).")
        elif audio_status == "transcribed":
            what_went_well.append("Response was captured and transcribed.")

    # Deduplicate keeping order
    what_went_well = list(dict.fromkeys(what_went_well))
    what_to_improve = list(dict.fromkeys(what_to_improve))
    observations = list(dict.fromkeys(observations))

    if not what_to_improve and audio_status == "transcribed":
        what_to_improve.append("Strong delivery on this prompt — continue polishing conciseness and measurable outcomes.")

    return {
        "question": question_text,
        "transcript": transcript_display,
        "raw_text": raw_text,
        "audio_status": audio_status,
        "video_status": video_status,
        "audio_available": audio_avail,
        "meaningful": meaningful,
        "word_count": words,
        "words_per_minute": wpm,
        "speech_rate": rate,
        "duration_seconds": duration_s,
        "answer_length_status": length_status,
        "filler_words": fillers,
        "filler_details": filler_details,
        "pauses": pauses,
        "fluency_score": fluency,
        "repetitions": repetitions,
        "audio_feedback": audio_feedback,
        "content_eval": content_eval,
        "answer_quality_score": content_eval["answer_quality_score"],
        "face_detected": face_detected,
        "eye_contact": eye_contact,
        "movement": movement,
        "movement_level": movement_level,
        "face_presence_pct": face_presence_pct,
        "face_centering_pct": face_centering_pct,
        "approx_camera_facing_pct": camera_facing_pct,
        "forward_facing_pct": forward_facing_pct,
        "yaw_std": yaw_std,
        "upper_body_visible": upper_body_visible,
        "shoulder_tilt_deg": shoulder_tilt,
        "total_frames": total_frames,
        "face_frames": face_frames,
        "face_position": face_pos,
        "gaze_direction": gaze_dir,
        "posture": posture,
        "what_went_well": what_went_well,
        "what_to_improve": what_to_improve,
        "observations": observations,
    }


def generate_mock_interview_summary(
    questions: list,
    video_results: list,
    audio_results: list,
    scores: dict = None,
    feedback: dict = None,
    candidate_name: str = ""
) -> dict:
    """
    Assembles a comprehensive, structured evaluation dictionary for the entire Mock HR interview.
    Used consistently by the Streamlit results UI, SQLite history saving, and PDF generator.
    """
    if scores is None:
        scores = calculate_scores(video_results, audio_results)
    if feedback is None:
        feedback = generate_feedback(scores)

    total_q = len(questions)
    audio_q = scores.get("audio_questions_evaluated", 0)
    video_q = scores.get("video_questions_evaluated", 0)

    question_evals = []
    for i in range(total_q):
        q_text = questions[i]
        v_res = video_results[i] if i < len(video_results) else {}
        a_res = audio_results[i] if i < len(audio_results) else {}
        question_evals.append(evaluate_mock_question(q_text, v_res, a_res))

    answered_count = sum(1 for q in question_evals if q["audio_status"] == "transcribed")
    unanswered_count = sum(1 for q in question_evals if q["audio_status"] == "silent")
    audio_unavailable_count = sum(1 for q in question_evals if q["audio_status"] == "unavailable")

    # Average real answer-quality heuristic across transcribed responses (None when none)
    aq_scores = [q["answer_quality_score"] for q in question_evals if q["answer_quality_score"] is not None]
    answer_quality_score = round(sum(aq_scores) / len(aq_scores)) if aq_scores else None

    # Weighted real face-visibility indicator across all captured frames (None when 0 frames)
    total_frames_all = sum(q["total_frames"] for q in question_evals)
    total_face_frames_all = sum(q["face_frames"] for q in question_evals)
    if total_frames_all > 0:
        visual_indicator_score = round((total_face_frames_all / total_frames_all) * 100)
    else:
        visual_indicator_score = None

    # Aggregate repeated words & phrases across interview
    rep_phrases_agg = {}
    rep_words_agg = {}
    rep_consec_count = 0
    for q in question_evals:
        rep = q.get("repetitions") or {}
        for p, c in (rep.get("repeated_phrases") or {}).items():
            rep_phrases_agg[p] = rep_phrases_agg.get(p, 0) + c
        for w, c in (rep.get("repeated_words") or {}).items():
            rep_words_agg[w] = rep_words_agg.get(w, 0) + c
        rep_consec_count += sum(item.get("count", 0) for item in (rep.get("consecutive_repetitions") or []))

    # Build grounded executive Observations list (factual speech, visual, repetition, coverage)
    overall_observations = []
    if answered_count > 0:
        wpms = [q["words_per_minute"] for q in question_evals if q["audio_status"] == "transcribed" and q["words_per_minute"] > 0]
        if wpms:
            overall_observations.append(f"Average speaking rate across {len(wpms)} transcribed answer(s): {round(sum(wpms)/len(wpms), 1)} WPM.")
    if unanswered_count > 0:
        overall_observations.append(f"{unanswered_count} of {total_q} question(s) had no detected speech (marked unanswered).")
    if audio_unavailable_count > 0:
        overall_observations.append(f"{audio_unavailable_count} of {total_q} question(s) experienced audio capture/transcription unavailability.")
    if rep_consec_count > 0:
        overall_observations.append(f"Detected {rep_consec_count} back-to-back word/phrase repetition(s) across responses.")
    if rep_phrases_agg:
        top_p, top_pc = max(rep_phrases_agg.items(), key=lambda kv: kv[1])
        overall_observations.append(f"Repeated phrase observed across answers: '{top_p}' ({top_pc} times).")
    elif rep_words_agg:
        top_w, top_wc = max(rep_words_agg.items(), key=lambda kv: kv[1])
        overall_observations.append(f"Frequently repeated content word: '{top_w}' ({top_wc} times).")
    if visual_indicator_score is not None:
        overall_observations.append(
            f"Face visibility across all captured frames: {visual_indicator_score}% ({total_face_frames_all}/{total_frames_all} frames)."
        )
        gaze_vals = [q["approx_camera_facing_pct"] for q in question_evals if q["approx_camera_facing_pct"] is not None]
        if gaze_vals:
            overall_observations.append(
                f"Average landmark-estimated camera-facing gaze: {round(sum(gaze_vals)/len(gaze_vals))}%."
            )
    else:
        overall_observations.append("No camera frames were available for visual analysis.")

    # Enrich strengths / improvements with concrete content & repetition signals
    strengths = list(feedback["positive"])
    improvements = list(feedback["improvement"])
    if answer_quality_score is not None and answer_quality_score >= 70:
        strengths.append(f"Strong answer relevance and supporting detail across {answered_count} transcribed response(s).")
    if rep_phrases_agg:
        top_p, top_pc = max(rep_phrases_agg.items(), key=lambda kv: kv[1])
        improvements.append(f"Vary repeated phrasing such as '{top_p}' ({top_pc} occurrences) for clearer delivery.")
    elif rep_consec_count > 0:
        improvements.append("Pause briefly between thoughts instead of repeating words back-to-back.")

    # Coverage calculations
    audio_coverage_pct = round((audio_q / total_q) * 100, 1) if total_q > 0 else 0.0
    video_coverage_pct = round((video_q / total_q) * 100, 1) if total_q > 0 else 0.0

    if total_q == 0:
        coverage_status = "No Questions Recorded"
    elif audio_q == total_q and video_q == total_q:
        coverage_status = "Full (100% Audio & Video)"
    elif audio_q == 0 and video_q > 0:
        coverage_status = "Visual Only (Audio Unavailable)"
    elif video_q == 0 and audio_q > 0:
        coverage_status = "Audio Only (Camera Unavailable)"
    elif audio_q == 0 and video_q == 0:
        coverage_status = "Incomplete (Hardware Unavailable)"
    else:
        coverage_status = f"Partial ({video_q}/{total_q} Video, {audio_q}/{total_q} Audio)"

    limitations = [
        "Audio analysis evaluates transcribed speech (word count, WPM, filler words, repetitions, and duration-estimated pauses). Background noise and accent recognition accuracy can affect transcripts.",
        "Visual analysis uses OpenCV/MediaPipe landmark estimates across sampled frames (face visibility, head orientation, approximate gaze direction, and shoulder alignment when visible).",
        "This tool does NOT determine exact eye contact, emotions, confidence, honesty, personality, or nervousness as psychological facts.",
        "HR answer quality indicators evaluate observable keyword relevance, examples, outcomes, and length — not definitive hiring readiness.",
        "Lighting, camera quality, frame rate, and microphone clarity can affect measurement reliability. Results are for practice and self-improvement only.",
    ]
    if total_q > 0 and audio_q < total_q:
        limitations.append(
            f"Audio capture was unavailable on {total_q - audio_q} of {total_q} question(s); communication evaluation was adjusted accordingly."
        )
    if total_q > 0 and video_q < total_q:
        limitations.append(
            f"Face presence was absent or intermittent on {total_q - video_q} of {total_q} question(s)."
        )

    return {
        "candidate_name": candidate_name or "Candidate",
        "timestamp": datetime.now().strftime("%B %d, %Y - %I:%M %p"),
        "total_questions": total_q,
        "answered_count": answered_count,
        "unanswered_count": unanswered_count,
        "audio_unavailable_count": audio_unavailable_count,
        "audio_questions_evaluated": audio_q,
        "video_questions_evaluated": video_q,
        "audio_coverage_pct": audio_coverage_pct,
        "video_coverage_pct": video_coverage_pct,
        "coverage_status": coverage_status,
        "overall_score": feedback["overall_score"],
        "verdict": feedback["verdict"],
        "verdict_class": feedback["verdict_class"],
        "score_note": feedback.get("score_note", ""),
        "confidence_score": scores["confidence"],
        "nervousness_score": scores["nervousness"],
        "communication_score": scores["communication"] if audio_q > 0 else None,
        "answer_quality_score": answer_quality_score,
        "visual_indicator_score": visual_indicator_score,
        "repeated_words_summary": rep_words_agg,
        "repeated_phrases_summary": rep_phrases_agg,
        "consecutive_repetitions_total": rep_consec_count,
        "scores": scores,
        "feedback": feedback,
        "strengths": list(dict.fromkeys(strengths)),
        "improvements": list(dict.fromkeys(improvements)),
        "critical_issues": feedback["negative"],
        "observations": list(dict.fromkeys(overall_observations)),
        "question_evaluations": question_evals,
        "limitations": limitations,
    }
