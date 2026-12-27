# InterviewSense AI — Mock Interview and Performance Analysis System

InterviewSense AI is a Python + Streamlit web application that simulates **HR/Behavioural** and **Technical** interviews, analyzes observable speech and webcam cues, scores responses with rule-based evaluation engines, saves each authenticated user's history in SQLite, tracks progress over time, and exports downloadable PDF reports.

---

## Problem Statement

Students and job seekers frequently prepare for interviews without structured, repeatable feedback across communication delivery, technical accuracy, and long-term progress tracking. Existing practice tools are often manual, lack session persistence, or provide no multi-attempt comparison.

## Project Objectives

1. Provide realistic, guided **HR/Behavioural** and **Technical** mock interview simulations in a single web interface.
2. Combine observable webcam cues (OpenCV + MediaPipe) and speech telemetry (SpeechRecognition + text analysis) without making unsupported psychological claims.
3. Evaluate technical responses using domain-specific concept matching and structured criteria scoring.
4. Secure multi-user access with salted PBKDF2-HMAC-SHA256 authentication and strict user-level data isolation.
5. Automatically persist completed interviews in SQLite with database-backed idempotency and visualize trends in a **Personal Progress Dashboard**.
6. Generate structured, downloadable PDF performance reports for both HR and Technical interviews.

---

## Key Features

- **User Registration & Authentication:** Salted PBKDF2-HMAC-SHA256 password hashing (310,000 iterations), unique email enforcement, opaque server-side refresh tokens, logout revocation, and protected-page gating.
- **HR / Behavioural Mock Interview:** 5-question guided simulation, automatic text-to-speech (`pyttsx3`), live webcam preview, audio recording & transcription, observable framing/gaze/posture/movement cues, speech rate/filler/pause/fluency analysis, final verdict, and HR PDF report export.
- **Technical Interview:** 12 technical domains, skill/difficulty/question-count selection (`3`, `5`, `10`, `15` questions), duplicate avoidance, 15-second voice capture with answer review/editing and re-transcription, criteria-based evaluation (Correctness `/40`, Concepts `/25`, Relevance `/15`, Completeness `/15`, Explanation `/5`), combined summary, improvement roadmap, and Technical PDF report export.
- **SQLite Persistence & Persistent Idempotency:** Schema v2 (`users`, `interview_sessions`, `interview_answers`), foreign-key enforcement with cascade deletes, atomic transactions, and a partial `UNIQUE` index on `(user_id, interview_type, run_id)` preventing duplicates across reruns, refreshes, and server restarts.
- **Personal Progress Dashboard:** Per-user statistics (total/HR/Technical counts, non-NULL averages, best/latest scores), Altair trend and distribution charts, HR vs Technical comparison, previous-attempt deltas, data-driven observations and recommendations, recurring feedback themes, and an ownership-verified interview detail inspector.
- **PDF Reports:** Structured multi-page PDF reports built with PyMuPDF (`pymupdf`) for both HR and Technical modes.

---

## Technologies Used

| Layer | Technology |
|---|---|
| UI Framework | Streamlit `1.60.0`, Starlette `0.52.1`, Altair `5.5.0` |
| Computer Vision | OpenCV (`opencv-python 4.11.0.86`), MediaPipe `0.10.21`, NumPy `1.26.4`, Pillow `10.4.0` |
| Audio & Speech | `SpeechRecognition 3.19.0`, `PyAudio 0.2.14`, `pyttsx3 2.99` |
| Data & Analytics | SQLite (Python stdlib `sqlite3`), Pandas `2.3.3` |
| PDF Generation | PyMuPDF (`pymupdf 2.3`) |
| Authentication | Python stdlib `hashlib` (PBKDF2-HMAC-SHA256), `secrets`, `hmac` |

---

## System Requirements

- **OS:** Windows 11 (recommended for native `pyttsx3` SAPI audio and `PyAudio` support)
- **Python:** Python **3.12** (verified with Python `3.12.10`)
- **Hardware:** Webcam and microphone (optional for technical text editing/review; required for live recording)
- **Internet:** Required only when using Google SpeechRecognition API for live voice-to-text transcription

---

## Windows 11 Installation & Startup

```powershell
# 1. Navigate to the project folder
cd "c:\Users\Asus\Desktop\InterviewSense AI - real"

# 2. (Recommended) Create and activate a clean Python 3.12 virtual environment
py -3.12 -m venv .venv_clean
.\.venv_clean\Scripts\Activate.ps1

# 3. Install verified dependencies
pip install -r requirements.txt

# 4. Run the application
streamlit run app.py --server.headless true --server.port 8501
```

Open **http://localhost:8501** in your browser. Allow camera and microphone permissions when prompted during an interview.

> **Important dependency pins:** `starlette==0.52.1` avoids a Starlette 1.x / Streamlit 1.60.0 static video gzip crash, and `protobuf==4.25.8` keeps `mediapipe==0.10.21` compatible. Do not upgrade those blindly.

---

## Project Folder Structure

```text
InterviewSense AI - real/
├── app.py                              # Slim Streamlit router & auth/DB bootstrap
├── requirements.txt                    # Verified pinned dependencies
├── .streamlit/config.toml              # Static serving & headless config
├── assets/                             # Background media assets
├── static/background_video.mp4         # Served background video
├── data/interviewsense.db              # Auto-created SQLite DB (ignored by Git)
├── docs/                               # Architecture, DB, auth, history, dashboard, testing, guide, slides
├── src/interviewsense/
│   ├── analysis/                       # Video (MediaPipe/OpenCV), audio, technical evaluation
│   ├── auth/                           # PBKDF2 hashing, auth service, session & ownership gating
│   ├── core/                           # Scoring, insights, session state, shared helpers
│   ├── data/                           # 12-domain technical question bank
│   ├── database/                       # SQLite connection, schema v2 migration, CRUD ops
│   ├── reports/                        # HR & Technical PDF report generators (PyMuPDF)
│   ├── services/                       # Speech capture, interview history saving, dashboard analytics
│   ├── ui/                             # Auth, landing, mode selection, HR, Technical, dashboard pages
│   └── utils/                          # Theme CSS, TTS playback, scroll helpers
└── tests/                              # 18 automated test files (131 unittest + 7 scripts)
```

---

## Database Overview

SQLite (`data/interviewsense.db`, schema version `2`, `PRAGMA foreign_keys = ON`, override path with `INTERVIEWSENSE_DB_PATH`):

- `users` — accounts with unique case-insensitive `email` and salted `password_hash` only
- `interview_sessions` — completed/in-progress/cancelled sessions with nullable `run_id` and partial unique index on `(user_id, interview_type, run_id) WHERE run_id IS NOT NULL`
- `interview_answers` — per-question text, submitted answer, score, and evaluation feedback

See [docs/database.md](docs/database.md) and [docs/architecture.md](docs/architecture.md) for full details.

---

## Running Automated Tests

```powershell
# Core Phase 2-6 unittest suites (isolated temporary databases)
py -3.12 -m unittest tests/test_database.py tests/test_auth.py tests/test_interview_history.py tests/test_progress_dashboard.py tests/test_phase6_validation.py -v

# Additional existing unittest suites
py -3.12 -m unittest tests/test_mock_interview_scoring.py tests/test_mock_interview_report.py tests/test_mock_interview_e2e_workflow.py tests/test_phase2_speech.py tests/test_phase4_analytics.py tests/test_technical_interview_e2e.py -v
```

See [docs/complete_application_testing.md](docs/complete_application_testing.md) for the full 18-file inventory and Windows 11 manual checklist.

---

## Known Limitations

- **No external LLM / emotion recognition:** Evaluation is deterministic/rule-based using concept matching, rubric scoring, speech telemetry, and observable webcam cues (framing, gaze approximation, movement, posture). It does not claim to diagnose emotion, personality, or psychology.
- **Speech transcription dependency:** Live voice-to-text uses `SpeechRecognition`'s Google Web Speech API and requires internet access; unavailable audio is handled gracefully without unfair penalties.
- **Schema metadata storage:** Technical `domain`, `skills`, and `difficulty` are stored inside `interview_sessions.feedback_summary` to preserve Phase 2 schema compatibility; HR per-question overall numeric score is stored as `NULL` (`fluency_score` preserved in `feedback`).
- **Session refresh persistence:** Browser refresh persistence uses an in-memory server token registry mapped to an opaque 256-bit URL token; restarting the Python server requires logging in again (while saved SQLite history persists permanently).
- **Non-fatal upstream warnings:** Legacy UI files still contain `use_container_width` deprecation warnings in Streamlit `1.60.0` (Phase 3/5 UI files use `width="stretch"`), and `speech_recognition` emits Python 3.13 `aifc`/`audioop` deprecation warnings.
