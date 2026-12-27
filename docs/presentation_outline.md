# InterviewSense AI — 15-Slide Project Presentation Outline

> This outline preserves a clean 15-slide structure and distinguishes **implemented features** from **future scope**. No external LLM or emotion-detection claims are made.

1. **Slide 1 — Title Slide**
   - *InterviewSense AI: Mock Interview and Performance Analysis System*
   - Team details, guide name, department, academic year.
2. **Slide 2 — Introduction & Motivation**
   - Why structured mock interview practice matters; gap between one-off practice and tracked improvement.
3. **Slide 3 — Problem Statement**
   - Students lack combined behavioural/speech/technical practice, persistent history, and measurable progress comparison across attempts.
4. **Slide 4 — Project Objectives**
   - Dual HR & Technical simulation, webcam & speech telemetry, rubric-based technical evaluation, secure multi-user SQLite persistence, progress analytics, PDF export.
5. **Slide 5 — System Architecture Overview**
   - High-level diagram from `docs/architecture.md`: Streamlit UI → Auth Gate → HR/Technical Flows → Analysis/Evaluation → Atomic SQLite History Service → Dashboard & PDF Reports.
6. **Slide 6 — Technology Stack**
   - Python 3.12, Streamlit `1.60.0`, Starlette `0.52.1`, Altair `5.5.0`, SQLite, OpenCV, MediaPipe, SpeechRecognition, PyAudio, pyttsx3, Pandas, PyMuPDF, stdlib PBKDF2-HMAC-SHA256.
7. **Slide 7 — Secure User Authentication & Isolation *(New — Phase 3)***
   - Registration & Login UI, PBKDF2-HMAC-SHA256 (310,000 iterations + unique 16-byte random salt), generic error messages, opaque 256-bit refresh tokens, logout revocation, protected-page gating, multi-user isolation.
8. **Slide 8 — Database Design & Persistent Idempotency *(New — Phase 2 & 4)***
   - ER diagram: `users (1) —< (N) interview_sessions (1) —< (N) interview_answers`.
   - Schema v2, foreign keys with cascade delete, atomic transactions, `run_id` column + partial `UNIQUE (user_id, interview_type, run_id)` index preventing duplicate records across reruns, refreshes, and server restarts.
9. **Slide 9 — HR / Behavioural Interview Workflow**
   - 5-question simulation, TTS playback, 3s countdown, live webcam & audio capture, MediaPipe framing/gaze/movement/posture cues, WPM/fillers/pauses/fluency telemetry, verdict & automatic saving.
10. **Slide 10 — Technical Interview Workflow & Evaluation**
    - 12 domains, skill/difficulty/length selection, 15s voice capture, submission review/re-transcription/editing, rubric scoring (Correctness `/40`, Concepts `/25`, Relevance `/15`, Completeness `/15`, Explanation `/5`), combined summary & roadmap.
11. **Slide 11 — Personal Progress Dashboard *(New — Phase 5)***
    - Overall KPIs, chronological Altair trend charts (Overall, HR, Technical), score distribution, HR vs Technical comparison, previous-attempt delta cards, NULL-score safe calculations.
12. **Slide 12 — Personalised Data-Driven Insights & Interview History *(New — Phase 4 & 5)***
    - Clearly separated factual **Observations** and **Recommendations** from actual saved scores and recurring feedback themes; ownership-verified history table and per-question detail inspector.
13. **Slide 13 — PDF Report Generation**
    - Multi-page HR and Technical PDF reports generated with PyMuPDF (`pymupdf`) containing scores, telemetry, per-question feedback, model answers, and disclaimers. *(Insert real exported PDF screenshots here during slide prep.)*
14. **Slide 14 — Testing & Validation Summary *(Phase 6)***
    - 18 automated test files executed: **131/131 `unittest` tests + 7/7 standalone scripts passed** on isolated temporary SQLite databases.
    - Covers DB migration, auth security, persistent idempotency & server restart recovery, dashboard math, PDF content extraction (PyMuPDF), audio/video edge cases, and multi-user isolation.
    - Clearly note manual Windows 11 live webcam/mic/audio verification items.
15. **Slide 15 — Conclusion, Known Limitations & Future Scope**
    - **Implemented:** Complete multi-user HR & Technical interview platform with persistent history, dashboard, and PDF exports.
    - **Current Limitations:** Rule-based evaluation (no LLM), observable visual cues only (no emotion diagnosis), Google Web Speech API requires internet, `domain`/`skills`/`difficulty` stored inside `feedback_summary`.
    - **Future Scope:** Optional LLM-based semantic grading, dedicated metadata columns, offline speech-to-text (e.g., Whisper), cloud deployment with HTTPS and persistent secret-backed session cookies, recruiter/mentor sharing mode.
