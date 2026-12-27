<div align="center">

<img src="assets/hero_robot.png" alt="InterviewSense AI" width="220" />

# InterviewSense AI

**Real-Time Mock Interview & Performance Analysis Platform**

*Practice HR and Technical interviews in a realistic environment, analyze observable speech and visual cues, track progress across attempts, and export structured PDF reports.*

<p>
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="Streamlit 1.60.0" src="https://img.shields.io/badge/Streamlit-1.60.0-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" />
  <img alt="OpenCV 4.11" src="https://img.shields.io/badge/OpenCV-4.11-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white" />
  <img alt="MediaPipe 0.10.21" src="https://img.shields.io/badge/MediaPipe-0.10.21-0097A7?style=for-the-badge" />
  <img alt="SQLite v2" src="https://img.shields.io/badge/SQLite-Schema_v2-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
  <img alt="PyMuPDF" src="https://img.shields.io/badge/PDF-PyMuPDF-0EA5E9?style=for-the-badge" />
  <img alt="Tests" src="https://img.shields.io/badge/Test_Files-19-22C55E?style=for-the-badge" />
</p>

<p>
  <a href="#-overview">Overview</a> •
  <a href="#-application-flow">Flow</a> •
  <a href="#-key-features">Features</a> •
  <a href="#-tech-stack">Tech Stack</a> •
  <a href="#-quick-start-windows-11">Quick Start</a> •
  <a href="#-architecture--database">Architecture</a> •
  <a href="#-testing">Testing</a> •
  <a href="#-documentation">Docs</a>
</p>

</div>

---

## 🎯 Overview

**InterviewSense AI** is a full-stack Python + Streamlit mock interview and performance analysis system built for students, fresh graduates, and job seekers preparing for **HR / Behavioural** and **Technical** interviews.

Unlike static question lists, InterviewSense AI provides a complete two-stage web experience—from a polished **public product website** to a secure, **multi-user authenticated workspace** backed by SQLite persistence, deterministic evaluation engines, interactive Altair analytics, and downloadable PyMuPDF reports.

### Problem Statement & Objectives

Candidates often prepare without structured, repeatable feedback on communication delivery, technical concept coverage, or long-term growth. InterviewSense AI addresses this by:

| Objective | How It's Delivered |
| :--- | :--- |
| **Realistic Practice** | Guided **HR** (5-question) and **Technical** (12-domain) mock interview workflows |
| **Observable Analysis** | Speech telemetry (`SpeechRecognition` + text metrics) and webcam cues (`OpenCV` + `MediaPipe`)—no unsupported psychological claims |
| **Explainable Scoring** | Deterministic, concept-based technical evaluation across five transparent rubric dimensions |
| **Secure Multi-User Access** | Salted `PBKDF2-HMAC-SHA256` hashing (310,000 iterations), route protection, and strict per-user data isolation |
| **Persistent Progress** | Atomic SQLite saving (schema v2) with database-backed idempotency and a **Personal Progress Dashboard** |
| **Portable Reports** | Multi-page downloadable PDF reports generated with PyMuPDF for both HR and Technical modes |

---

## 🧭 Application Flow

```mermaid
flowchart LR
    S["Splash Screen<br/>(~2s, once per session)"] --> P["Public Website<br/>Home · About · Features · Guidelines"]
    P -->|"Let's Get Started →"| A["Authentication<br/>Login / Register"]
    A --> H["Private Home<br/>Profile · Logout"]
    H --> M["Mode Selection"]
    H --> D["Personal Progress Dashboard"]
    M --> HR["HR Mock Interview<br/>5 Questions + Audio/Video"]
    M --> T["Technical Interview<br/>12 Domains + Rubric Eval"]
    HR --> HRR["HR Results & PDF"]
    T --> TR["Technical Results & PDF"]
    HRR --> DB[("SQLite v2<br/>Atomic & Idempotent")]
    TR --> DB
    DB --> D
```

---

## ✨ Key Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🌐 Two-Stage Public & Private Experience</h3>
      <ul>
        <li>Branded centered splash intro (runs once, never blocks reruns)</li>
        <li>Cohesive dark-navy & cyan glassmorphism public site: <strong>Home</strong>, <strong>About</strong>, <strong>Features</strong>, and <strong>Guidelines</strong></li>
        <li>Radio-free horizontal header with glowing cyan active underlines</li>
        <li>Clean private workspace after login with dynamic profile name & logout back to the public site</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🔐 Authentication & Data Isolation</h3>
      <ul>
        <li>Salted <code>PBKDF2-HMAC-SHA256</code> password hashing (310,000 iterations)</li>
        <li>Unique case-insensitive email enforcement & input validation</li>
        <li>Opaque 256-bit server-side session tokens for refresh resilience</li>
        <li>Protected-route gating and strict ownership checks on every DB query</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>💬 HR / Behavioural Mock Interview</h3>
      <ul>
        <li>5-question guided simulation with spoken prompts (<code>pyttsx3</code>)</li>
        <li>Live webcam preview & audio recording with transcription</li>
        <li>Observable cues: framing, gaze approximation, posture & movement</li>
        <li>Speech metrics: word count, WPM, filler words, pauses & fluency score</li>
        <li>Final verdict, actionable feedback, and HR PDF report export</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>💻 Technical Mock Interview</h3>
      <ul>
        <li><strong>12 domains</strong> with skill, difficulty & length selection (<code>3 / 5 / 10 / 15</code>)</li>
        <li>Duplicate-free question generation & 15s voice capture</li>
        <li>Answer review, manual editing & re-transcription before submit</li>
        <li>Transparent rubric: Correctness <code>/40</code> · Concepts <code>/25</code> · Relevance <code>/15</code> · Completeness <code>/15</code> · Explanation <code>/5</code></li>
        <li>Combined summary, roadmap & Technical PDF report export</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📈 Personal Progress Dashboard</h3>
      <ul>
        <li>Live SQLite metrics: total, HR & Technical counts, non-<code>NULL</code> averages, best & latest scores</li>
        <li>Interactive Altair score trends & performance distribution charts</li>
        <li>HR vs Technical comparison & chronological previous-attempt deltas</li>
        <li>Data-driven observations, recommendations & recurring feedback themes</li>
        <li>Ownership-verified interview detail & answer inspector</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🗄️ Reliable Persistence & PDF Reports</h3>
      <ul>
        <li>SQLite schema v2: <code>users</code>, <code>interview_sessions</code>, <code>interview_answers</code></li>
        <li><code>PRAGMA foreign_keys = ON</code> with cascade deletes & atomic transactions</li>
        <li>Persistent idempotency via partial <code>UNIQUE</code> index on <code>(user_id, interview_type, run_id)</code></li>
        <li>Zero duplicate records across reruns, refreshes, or server restarts</li>
        <li>Multi-page downloadable HR & Technical PDF reports (<code>PyMuPDF</code>)</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🛠 Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend & Server** | Streamlit `1.60.0` · Starlette `0.52.1` · Altair `5.5.0` · Custom Glassmorphism CSS & Inline SVGs |
| **Computer Vision** | OpenCV (`opencv-python 4.11.0.86`) · MediaPipe `0.10.21` · NumPy `1.26.4` · Pillow `10.4.0` |
| **Audio & Speech** | `SpeechRecognition 3.19.0` · `PyAudio 0.2.14` · `pyttsx3 2.99` |
| **Data & Persistence** | SQLite (Python stdlib `sqlite3`, Schema v2) · Pandas `2.3.3` |
| **PDF Reports** | PyMuPDF (`pymupdf 2.3`) |
| **Security** | Python stdlib `hashlib` (`PBKDF2-HMAC-SHA256`) · `secrets` · `hmac` |

> **Pinned Compatibility Notes**
> - `starlette==0.52.1` prevents a Starlette 1.x / Streamlit `1.60.0` gzip crash when serving `static/background_video.mp4`.
> - `protobuf==4.25.8` maintains compatibility with `mediapipe==0.10.21`. Do not upgrade these blindly.

---

## ⚡ Quick Start (Windows 11)

### System Requirements
- **OS:** Windows 11 *(recommended for native `pyttsx3` SAPI audio and `PyAudio`)*
- **Python:** Python **3.12** *(verified on `3.12.10`)*
- **Hardware:** Webcam & microphone *(required for live recording; optional for text review/editing)*
- **Network:** Required only for Google Web Speech API voice-to-text transcription

### 1. Clean Installation & Launch

```powershell
# Navigate to the project root
cd "c:\Users\Asus\Desktop\InterviewSense AI - real"

# Create and activate a clean Python 3.12 virtual environment
py -3.12 -m venv .venv_clean
.\.venv_clean\Scripts\Activate.ps1

# Install verified pinned dependencies
pip install -r requirements.txt

# Start the application
streamlit run app.py --server.headless true --server.port 8501
```

Open **http://localhost:8501** in your browser. Allow camera and microphone permissions when prompted during an interview.

### 2. Stop a Running Server

- In the foreground terminal: press **`Ctrl + C`**
- If running in the background on port `8501`:
  ```powershell
  Get-NetTCPConnection -LocalPort 8501 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
  ```

---

## 🏗 Architecture & Database

### Project Structure

```text
InterviewSense AI - real/
├── app.py                              # Slim Streamlit router, auth & DB bootstrap
├── requirements.txt                    # Verified pinned dependencies
├── .streamlit/config.toml              # Headless & static file serving config
├── assets/                             # Hero robot, About/Features/Guidelines illustrations & media
├── static/background_video.mp4         # Background video served on private app views
├── data/interviewsense.db              # Auto-created SQLite DB (gitignored)
├── docs/                               # Complete technical & user documentation (9 guides)
├── src/interviewsense/
│   ├── analysis/                       # Video (OpenCV/MediaPipe), audio & technical evaluation
│   ├── auth/                           # PBKDF2 hashing, auth service, session & ownership guards
│   ├── core/                           # Scoring, insights, session state & shared helpers
│   ├── data/                           # 12-domain technical question bank
│   ├── database/                       # Connection helper, schema v2 migrations & CRUD ops
│   ├── reports/                        # HR & Technical PDF report generators (PyMuPDF)
│   ├── services/                       # Speech capture, idempotent history saving & dashboard stats
│   ├── ui/                             # Splash, public pages, auth, private home, interviews & dashboard
│   └── utils/                          # Global theme CSS, TTS playback & scroll engine
└── tests/                              # 19 automated test files using isolated temporary DBs
```

### Database Schema (SQLite v2)

Stored at `data/interviewsense.db` by default (configurable via `INTERVIEWSENSE_DB_PATH`). Existing records are preserved across restarts; foreign keys are enforced (`PRAGMA foreign_keys = ON`).

| Table | Purpose | Key Constraints |
| :--- | :--- | :--- |
| **`users`** | Registered accounts (`user_id`, `name`, `email`, `password_hash`, timestamps) | Unique case-insensitive `email`; hashed passwords only |
| **`interview_sessions`** | HR & Technical attempts (`session_id`, `user_id`, `interview_type`, `interview_date`, `total_score`, `feedback_summary`, `status`, `run_id`) | FK → `users(user_id)`; partial `UNIQUE` index `(user_id, interview_type, run_id) WHERE run_id IS NOT NULL` |
| **`interview_answers`** | Per-question prompt, submitted answer, optional score & feedback | FK → `interview_sessions(session_id)` with cascade delete |

---

## 🧪 Testing

All automated tests run against **isolated temporary SQLite databases** and never touch `data/interviewsense.db`.

```powershell
# Public/private two-stage flow, Splash, Home, About, Features, Guidelines & Auth gating
py -3.12 -m unittest tests/test_public_private_flow.py -v

# Core Phase 2–6 suites (Database, Auth, History & Idempotency, Dashboard, Validation)
py -3.12 -m unittest tests/test_database.py tests/test_auth.py tests/test_interview_history.py tests/test_progress_dashboard.py tests/test_phase6_validation.py -v

# Scoring, reports, speech, analytics & end-to-end interview suites
py -3.12 -m unittest tests/test_mock_interview_scoring.py tests/test_mock_interview_report.py tests/test_mock_interview_e2e_workflow.py tests/test_phase2_speech.py tests/test_phase4_analytics.py tests/test_technical_interview_e2e.py -v
```

<details>
<summary><strong>View legacy verification scripts (4 scripts)</strong></summary>

```powershell
py -3.12 tests/test_landing_navigation.py
py -3.12 tests/test_clean_guidelines.py
py -3.12 tests/test_scroll_navigation_flow.py
py -3.12 tests/test_all_features.py
```

</details>

---

## 📚 Documentation

| Document | Contents |
| :--- | :--- |
| [docs/architecture.md](docs/architecture.md) | System architecture, module responsibilities & data flows |
| [docs/user_guide.md](docs/user_guide.md) | Step-by-step guide for registration, interviews, reports & dashboard |
| [docs/database.md](docs/database.md) | SQLite schema v2, indexes, migrations & persistent idempotency |
| [docs/authentication.md](docs/authentication.md) | Password hashing, session tokens & ownership isolation |
| [docs/interview_history.md](docs/interview_history.md) | Automatic atomic saving & duplicate prevention |
| [docs/progress_dashboard.md](docs/progress_dashboard.md) | Metrics, Altair charts, comparisons & insight generation |
| [docs/complete_application_testing.md](docs/complete_application_testing.md) | Full test inventory, edge cases & manual QA checklist |
| [docs/presentation_outline.md](docs/presentation_outline.md) | 15-slide major project presentation outline |
| [docs/release_readiness.md](docs/release_readiness.md) | Release checklist, backup guidance & final readiness notes |

---

## ⚠ Known Limitations

- **Deterministic analysis (no external LLM / emotion diagnosis):** Feedback relies on concept matching, rubric scoring, observable speech telemetry, and webcam framing cues—not psychological, personality, or medical assessments.
- **Online speech recognition:** Live voice-to-text uses `SpeechRecognition`'s Google Web Speech API and requires an active internet connection; missing or failed audio is handled gracefully without unfair penalties.
- **Technical metadata storage:** Domain, skills, and difficulty are stored inside `interview_sessions.feedback_summary` to preserve schema v2 compatibility; HR per-question numeric scores remain `NULL` (with `fluency_score` stored in `feedback`).
- **Session token lifetime:** Browser-refresh tokens live in an in-memory server registry, so restarting Python prompts users to sign in again while all SQLite history stays safely persisted.
- **Upstream deprecation notices:** Some legacy UI modules still use `use_container_width` (newer Phase 3/5 views use `width="stretch"`), and `speech_recognition` emits Python 3.13 `aifc`/`audioop` deprecation warnings.

---

<div align="center">

**InterviewSense AI** · Built with Python, Streamlit, OpenCV, MediaPipe & SQLite

*Prepare · Practise · Analyse · Improve · Succeed*

</div>
