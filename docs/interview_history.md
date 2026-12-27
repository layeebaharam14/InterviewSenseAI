# InterviewSense AI — Interview History & Automatic Saving (Phase 4)

This document explains how Phase 4 integrates the existing **HR** and **Technical** interview workflows with the Phase 2 SQLite database and Phase 3 authentication system.

> **Scope note:** Phase 4 implements automatic saving, ownership-enforced retrieval helpers, idempotency, and tests. It does **not** add a new history dashboard UI (Phase 5) or change any existing interview questions, scoring formulas, evaluation logic, or PDF report generation.

---

## Service Module

```text
src/interviewsense/services/interview_history.py
```

Reuses the existing database tables and CRUD functions in `src/interviewsense/database/` (`create_interview_session`, `update_interview_session`, `save_interview_answer`, `get_interview_session_by_id`, `get_interview_sessions`, `get_session_answers`, `db_connection`). No schema changes, second database, or duplicate tables were needed.

---

## Database Tables Used

- **`interview_sessions`** (`session_id`, `user_id`, `interview_type`, `interview_date`, `total_score`, `feedback_summary`, `status`, `created_at`, `run_id`)
- **`interview_answers`** (`answer_id`, `session_id`, `question`, `submitted_answer`, `score`, `feedback`, `created_at`)

Schema v2 adds the nullable `run_id` column via a backward-compatible `ALTER TABLE` migration and a partial unique index `idx_interview_sessions_user_type_run_id` on `(user_id, interview_type, run_id) WHERE run_id IS NOT NULL`. Existing legacy rows (`run_id = NULL`) are preserved untouched and never deleted.

---

## How HR Interview Saving Works

- Triggered automatically in `src/interviewsense/ui/hr_results.py` after `generate_mock_interview_summary(...)` produces the real evaluation summary.
- **Completion guard:** Saves only when `total_questions > 0`, `question_index >= total_questions`, and both `video_results` and `audio_results` contain entries for every question.
- **Stored session fields:**
  - `interview_type`: `"HR"`
  - `total_score`: `summary["overall_score"]` (clamped `0–100`)
  - `status`: `"completed"`
  - `feedback_summary`: verdict, coverage, confidence/nervousness/communication metrics, score note, strengths, areas to improve, and critical issues.
- **Stored per-question answer fields:**
  - `question`: exact question text
  - `submitted_answer`: raw transcribed speech when `audio_status == "transcribed"`, otherwise `None` (no fake text)
  - `score`: `None` (the existing HR evaluator computes an overall score and per-question `fluency_score`, not an overall numeric score per question)
  - `feedback`: audio/video status, speech telemetry (WPM, word count, fillers, pauses, fluency score), visual telemetry (eye contact, movement, posture, framing), what went well, and what to improve.
- **Run ID lifecycle:** A fresh `hr_run_id` is generated in `start_mock_interview()` (`mode_selection.py`) and on **Restart Interview** (`hr_results.py`).

---

## How Technical Interview Saving Works

- Triggered automatically in `src/interviewsense/ui/technical_results.py` after `evaluate_technical_interview(...)` completes and `generate_combined_summary(...)` runs.
- **Completion guard:** Saves only when `technical_evaluation_completed` is `True` and `results["total_questions"] > 0`.
- **Stored session fields:**
  - `interview_type`: `"Technical"`
  - `total_score`: `results["overall_score"]` (clamped `0–100`)
  - `status`: `"completed"`
  - `feedback_summary`: domain, difficulty, selected skills, performance level, answered/unanswered counts, strongest/weakest skill, and combined summary highlights.
- **Stored per-question answer fields:**
  - `question`: exact question text
  - `submitted_answer`: candidate's answer text, or `None` when unanswered/blank
  - `score`: exact per-question numeric score (`0–100`) from `evaluate_technical_answer()`
  - `feedback`: domain/skill/difficulty/question type, criteria breakdown (Correctness `/40`, Concepts `/25`, Relevance `/15`, Completeness `/15`, Explanation `/5`), final evaluation, what went well, missing points, and areas to improve.
- **Run ID lifecycle:** A fresh `technical_session_id` is generated when clicking **Generate Technical Interview** (`technical_setup.py`) and **Retake Technical Interview** (`technical_results.py`).

---

## Authenticated User Identification & Ownership Isolation

- Both `hr_results.py` and `technical_results.py` call the persistence helpers **without** passing any UI-supplied user ID.
- `interview_history.py` resolves the user strictly via `get_current_user_id()` from `src/interviewsense/auth`.
- Unauthenticated calls return `None` / `[]` without writing or leaking records.
- `get_user_interview_history()` and `get_user_interview_details()` verify ownership using `check_record_ownership()` and `user_id`-scoped SQL queries. User A cannot read or modify User B's sessions or answers.
- Logging out or switching users clears `hr_run_id`, `hr_saved_session_id`, and `technical_saved_session_id` via `_INTERVIEW_RESET_KEYS` in `src/interviewsense/auth/session.py`.

---

## Duplicate Prevention & Transaction Safety

1. **Atomic transactions:** Each save creates the session (`status='in_progress'`, storing `run_id`), inserts all `interview_answers`, and marks the session `status='completed'` inside a single `db_connection()` transaction. If any step raises an error, the entire transaction rolls back — leaving neither partial answers nor a claimed `run_id`.
2. **Persistent database-backed idempotency:** SQLite enforces `UNIQUE (user_id, interview_type, run_id) WHERE run_id IS NOT NULL`. Repeated Streamlit reruns, browser refreshes, application restarts, and concurrent retry attempts return the existing committed record instead of creating duplicates.
3. **User scoping:** Because uniqueness is scoped to `(user_id, interview_type, run_id)`, two different users using the same `run_id` remain completely isolated and never interfere with or see each other's records.
4. **Incomplete interview protection:** Interviews that are not finished fail the completion guard and are never marked `completed`.

---

## Known Schema / Workflow Limitations

- The existing Phase 2 `interview_sessions` schema does not have dedicated `domain`, `skills`, or `difficulty` columns, and `test_database.py` verifies the exact column set. To preserve 100% backward compatibility without altering the schema, those fields are stored cleanly inside `feedback_summary` (and per-question `skill`/`difficulty`/`criteria_scores` inside `interview_answers.feedback`).
- The existing HR evaluator (`evaluate_mock_question`) does not calculate an overall numeric score per individual question, so `interview_answers.score` is stored as `NULL` for HR interviews while `fluency_score` is preserved inside `feedback`.

---

## Running All Tests

```powershell
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m unittest tests/test_database.py tests/test_auth.py tests/test_interview_history.py -v
```
