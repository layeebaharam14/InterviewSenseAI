# InterviewSense AI — System Architecture

## High-Level Architecture

```mermaid
flowchart TD
    User["User Browser (Streamlit UI)"] --> App["app.py (Router & Guard)"]
    App --> DBInit["database/schema.py (initialize_database)"]
    App --> AuthGate["auth/session.py (enforce_authentication)"]
    AuthGate -->|Unauthenticated| AuthUI["ui/auth.py (Login / Register)"]
    AuthUI --> AuthSvc["auth/service.py + auth/passwords.py"]
    AuthSvc --> DB["database/operations.py + connection.py"]
    DB --> SQLite[("SQLite: data/interviewsense.db (v2)")]

    AuthGate -->|Authenticated| Home["ui/landing.py & ui/mode_selection.py"]
    Home --> HRFlow["HR Interview (hr_interview.py -> hr_results.py)"]
    Home --> TechFlow["Technical Interview (technical_setup -> interview -> submission -> results)"]
    Home --> Dash["ui/progress_dashboard.py (Personal Progress Dashboard)"]

    HRFlow --> Audio["analysis/audio_analysis.py"]
    HRFlow --> Video["analysis/video_analysis.py (OpenCV + MediaPipe)"]
    HRFlow --> Core["core/scoring.py + core/insights.py"]
    HRFlow --> HRPDF["reports/hr_report_pdf.py (PyMuPDF)"]
    HRFlow --> HistorySvc["services/interview_history.py"]

    TechFlow --> QBank["data/technical_questions.py (12 domains)"]
    TechFlow --> Speech["services/technical_speech.py"]
    TechFlow --> TechEval["analysis/technical_evaluation.py"]
    TechFlow --> TechPDF["reports/technical_report_pdf.py (PyMuPDF)"]
    TechFlow --> HistorySvc

    HistorySvc --> DB
    Dash --> DashSvc["services/progress_dashboard.py"]
    DashSvc --> HistorySvc
```

---

## Core Subpackages (`src/interviewsense/`)

| Subpackage | Responsibility |
|---|---|
| `database/` | Configurable SQLite connection manager, foreign-key enforcement, schema v2 migration (`run_id` + partial UNIQUE index), parameterised CRUD operations. |
| `auth/` | PBKDF2-HMAC-SHA256 hashing (`310,000` iterations, unique 16-byte random salt), registration/login validation, opaque server-side refresh tokens, logout clearing, ownership helpers. |
| `ui/` | Streamlit screens for Login, Register, Account Bar, Landing, Mode Selection, HR Interview/Results, Technical Setup/Interview/Submission/Results, and Personal Progress Dashboard. |
| `services/` | Technical speech capture & normalization (`technical_speech.py`), atomic idempotent persistence (`interview_history.py`), and dashboard aggregation/insight engine (`progress_dashboard.py`). |
| `analysis/` | OpenCV + MediaPipe video cues (`video_analysis.py`), speech telemetry (`audio_analysis.py`), and rubric/concept-matching technical evaluation (`technical_evaluation.py`). |
| `core/` | HR scoring (`scoring.py`), feedback & summary assembly (`insights.py`), Streamlit session defaults (`session_state.py`), shared helpers (`app_helpers.py`). |
| `data/` | Static 12-domain technical question bank (`technical_questions.py`). |
| `reports/` | Multi-page PyMuPDF report builders for HR (`hr_report_pdf.py`) and Technical (`technical_report_pdf.py`). |
| `utils/` | Glassmorphic dark-navy CSS theme, background video serving, `pyttsx3` TTS playback, and scroll helpers (`styling.py`). |

---

## Key Workflows

### 1. Authentication & Session Lifecycle
- `app.py` calls `initialize_database()` (idempotent) and `enforce_authentication()` on every request.
- Unauthenticated visitors hitting any protected route (`landing`, `mode_selection`, `technical_*`, `interview`, `results`, `progress_dashboard`) are redirected to `login`.
- Successful login registers an opaque 256-bit random token server-side bound to `(user_id, resolved_db_path)` and places only the token in `st.query_params["auth_session"]`.
- Logout revokes the token server-side, removes the query param, wipes auth + transient interview session keys, and returns to `login`.

### 2. HR Interview Workflow
- `mode_selection.py` (`start_mock_interview()`) selects 5 questions, creates a fresh `hr_run_id`, and resets `hr_saved_session_id`.
- `hr_interview.py` speaks each question, runs a 3s countdown, captures webcam frames + audio in parallel, and extracts video/audio metrics.
- `hr_results.py` runs `calculate_scores()` → `generate_feedback()` → `generate_mock_interview_summary()`, automatically saves completed interviews once via `save_completed_hr_interview()`, and provides HR PDF export.

### 3. Technical Interview Workflow
- `technical_setup.py` validates domain, skills, difficulty, and question count, generates unique questions, and assigns a fresh `technical_session_id`.
- `technical_interview.py` runs the automated 6-stage loop (display/speak → 3s countdown → 15s capture → stop/process → save → advance).
- `technical_submission.py` allows audio playback, re-transcription, and manual text editing before analysis.
- `technical_results.py` runs `evaluate_technical_interview()` + `generate_combined_summary()` + `generate_improvement_roadmap()`, auto-saves atomically via `save_completed_technical_interview()`, renders 5 analytics tabs, and exports the Technical PDF report.

### 4. Audio & Video Analysis
- **Audio:** word count, words per minute (WPM), speech rate classification, filler word counts/details, estimated pause count, fluency score, and graceful handling of silence vs hardware/API failure (`audio_failed=True`).
- **Video:** OpenCV frame capture + MediaPipe landmark processing for face presence %, face position/framing, eye contact / gaze orientation approximation, movement stability, multiple-face flag, and posture indicator.

### 5. Database & Persistent Idempotency
- Three normalized tables: `users`, `interview_sessions` (v2 adds nullable `run_id`), and `interview_answers`.
- Foreign keys enforced on every connection (`PRAGMA foreign_keys = ON;`) with `ON DELETE CASCADE`.
- Partial unique index `idx_interview_sessions_user_type_run_id` guarantees `(user_id, interview_type, run_id)` uniqueness when `run_id IS NOT NULL`.
- Each save inserts the session (`in_progress`), all answers, and updates status to `completed` inside one atomic SQLite transaction. Concurrent `DuplicateRunError` conflicts recover cleanly by returning the committed session.

### 6. Personal Progress Dashboard
- Reads strictly completed sessions belonging to `get_current_user_id()`, deduplicated by `session_id`, excluding `NULL` scores from averages/trends/distributions.
- Renders interactive Altair charts (overall/HR/Technical score trends, counts by type, score distribution, HR vs Technical grouped comparison).
- Produces factual **Observations** and **Recommendations** from actual score deltas, 3-attempt trends, practice balance, and recurring stored answer feedback lines.
- Includes an ownership-verified **Interview History** table and detail inspector.
