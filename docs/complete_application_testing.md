# InterviewSense AI — Complete Application Testing Report (Phase 6)

This document records the Phase 6 automated verification, bug fixes, regression checks, known limitations, and Windows 11 manual testing checklist across Phases 1–5.

---

## 1. Testing Strategy

- **Isolated databases:** All automated database, authentication, history, dashboard, and E2E tests run against temporary SQLite databases created via `tempfile.TemporaryDirectory()` and `INTERVIEWSENSE_DB_PATH`. The real `data/interviewsense.db` file was inspected only in **read-only mode** (`?mode=ro`) and never modified by automated tests.
- **Full regression coverage:** Executed all 17 existing test files plus the new `tests/test_phase6_validation.py` suite (18 test files total).
- **Exact distinction:** Hardware-dependent live browser, webcam, microphone, and Windows audio playback checks are listed separately under the **Manual Testing Checklist** below rather than claimed as automated passes.

---

## 2. Automated Test Inventory & Results

| Test File | Runner | Result | Count |
|---|---|---|---|
| `tests/test_database.py` | `unittest` | PASS | 17/17 |
| `tests/test_auth.py` | `unittest` | PASS | 16/16 |
| `tests/test_interview_history.py` | `unittest` | PASS | 11/11 |
| `tests/test_progress_dashboard.py` | `unittest` | PASS | 7/7 |
| `tests/test_phase6_validation.py` *(new)* | `unittest` | PASS | 4/4 |
| `tests/test_mock_interview_scoring.py` | `unittest` | PASS | 23/23 |
| `tests/test_mock_interview_report.py` | `unittest` | PASS | 12/12 |
| `tests/test_mock_interview_e2e_workflow.py` | `unittest` | PASS | 6/6 |
| `tests/test_phase2_speech.py` | `unittest` | PASS | 11/11 |
| `tests/test_phase4_analytics.py` | `unittest` | PASS | 20/20 |
| `tests/test_technical_interview_e2e.py` | `unittest` | PASS | 4/4 |
| `tests/test_all_features.py` | script | PASS *(after fix)* | 1/1 |
| `tests/test_clean_guidelines.py` | script | PASS | 1/1 |
| `tests/test_landing_navigation.py` | script | PASS | 1/1 |
| `tests/test_scroll_navigation_flow.py` | script | PASS | 1/1 |
| `tests/test_technical_ui_rendering.py` | script | PASS | 1/1 |
| `tests/test_phase1_full.py` | script | PASS | 1/1 |
| `tests/test_phase1_correction.py` | script | PASS *(TTS fallback inside sandbox)* | 1/1 |

**Totals:**
- **Test files discovered:** 18 (17 existing + 1 new Phase 6 validation suite)
- **Automated unit/integration tests (`unittest`):** 131 executed — **131 passed, 0 failed, 0 skipped**
- **Standalone verification scripts:** 7 executed — **7 passed, 0 failed, 0 skipped**

*(Note: `test_database.py` + `test_auth.py` + `test_interview_history.py` + `test_progress_dashboard.py` = 51/51 passed in 20.639s; `test_phase6_validation.py` = 4/4 passed in 6.953s.)*

---

## 3. Modules Verified

- **Database & Persistent Idempotency (`src/interviewsense/database/`):** schema v2 (`user_version = 2`), `run_id` column, `idx_interview_sessions_user_type_run_id` partial UNIQUE index, v1 → v2 migration preserving legacy rows, foreign-key enforcement, cascade deletion, transaction rollback, `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check = []`.
- **Authentication (`src/interviewsense/auth/`, `src/interviewsense/ui/auth.py`):** PBKDF2-HMAC-SHA256 hashing with unique random salt, verification & malformed-hash rejection, duplicate email prevention, empty/invalid field rejection, generic failed-login error, session refresh token persistence, logout token revocation, protected-page gating, and multi-user state reset.
- **HR Interview Workflow:** scoring, feedback, summary generation, automatic atomic saving, NULL score for per-question HR answers (no invented scores), silent/unavailable audio handling, PDF bytes + extracted text verification via PyMuPDF.
- **Technical Interview Workflow:** domain/skill/difficulty setup, question generation across 12 domains, duplicate avoidance, evaluation & concept matching, criteria breakdowns, automatic atomic saving, PDF bytes + extracted text verification via PyMuPDF.
- **Persistent Idempotency:** verified across repeated Streamlit reruns, simulated Python server restart (module reload), concurrent `DuplicateRunError` recovery, rollback-leaves-`run_id`-unclaimed retry, and cross-user same-`run_id` isolation.
- **Personal Progress Dashboard:** exact math check for totals, HR/Technical counts, non-NULL averages, best score, latest score, HR vs Technical comparison, previous-attempt delta, score trend/distribution data, deduplication, feedback theme extraction, observations vs recommendations, empty states, and strict ownership verification.
- **Audio & Video Analysis:** empty/silent/failed audio handling, filler word detection, WPM calculation, mocked mic/API failure handling, empty frame list and blank black frame MediaPipe processing.
- **UI & Navigation:** unauthenticated redirects on every protected page (`landing`, `mode_selection`, `technical_setup`, `technical_submission`, `technical_results`, `results`, `progress_dashboard`), Register → Login → Landing → Dashboard → Home → Mode Selection → Technical Setup → Logout flow with zero exceptions.

---

## 4. Bugs Discovered & Fixed

1. **Stale architectural assertion in `tests/test_all_features.py`:**
   - **Root cause:** `assert len(slim_lines) < 120` failed because Phases 3–5 legitimately added database init, authentication gating, login/register routes, account bar rendering, and the progress dashboard route (`app.py` is now 129 lines).
   - **Fix:** Updated the threshold to `< 160` lines and added assertions confirming the new `src/interviewsense/database` and `src/interviewsense/auth` subpackages exist.
   - **Verification:** Re-ran `tests/test_all_features.py` — exited `0`.

*(Previously caught & fixed during earlier phases: `st.session_state.current_tab` post-instantiation write in `landing.py` during Phase 5, `generate_technical_pdf_report(session_meta, results)` signature in `test_interview_history.py` during Phase 4, and `PathLike` import location in Phase 3.)*

---

## 5. Known Limitations & Warnings

- **Streamlit deprecation notices:** `use_container_width` emits non-fatal deprecation warnings in Streamlit `1.60.0` (targeted for cleanup in Phase 7 polish).
- **Python 3.13 deprecation notices:** `speech_recognition` imports `aifc` and `audioop`, and `test_phase2_speech.py` calls `unittest.makeSuite()`.
- **Sandbox TTS restriction:** Inside the sandboxed test run, `pyttsx3` COM/SAPI emitted `TTS Error: (-2147200967, ...)` and safely fell back to the `2.50s` estimated duration. Physical audio output should be checked manually on Windows 11.
- **Existing schema/evaluator constraints:** `domain`, `skills`, and `difficulty` are stored cleanly inside `feedback_summary` rather than separate columns; HR per-question overall numeric score is stored as `NULL` because `evaluate_mock_question()` only computes overall interview score and per-question `fluency_score`.
- **No emotion detection claim:** Visual analysis measures observable framing, gaze orientation, movement, and posture cues only.

---

## 6. Real Database Status (Read-Only Check)

- File: `data/interviewsense.db`
- `PRAGMA integrity_check;` → `ok`
- `PRAGMA user_version;` → `2`
- Indexes include `idx_interview_sessions_user_type_run_id`
- Row counts during check: `users: 1`, `sessions: 0`, `answers: 0` (untouched by automated tests)

---

## 7. Windows 11 Manual Testing Checklist

### Start the Application
```powershell
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m streamlit run app.py --server.headless true --server.port 8501
```
Open: http://localhost:8501

### Checklist
1. **Authentication & Accounts:**
   - Register **Account A** and **Account B** with unique emails and valid passwords.
   - Verify duplicate email rejection, invalid email rejection, mismatch rejection, and wrong-password generic error.
   - Log in as Account A → press `F5` (refresh) → confirm you remain logged in.
2. **HR Interview:**
   - Start an HR Mock Interview → allow camera & microphone permissions → verify question speech playback, 3s countdown, live video preview, recording timer, and transition to Results.
   - Refresh the HR Results page (`F5`) once and download/open the **HR PDF report**.
3. **Technical Interview:**
   - Open Technical Setup → pick a domain, skill, difficulty, and `3 Questions`.
   - Complete the interview → inspect/edit an answer on Submission Summary → continue to Results.
   - Refresh the Technical Results page (`F5`) once and download/open the **Technical PDF report**.
4. **Personal Progress Dashboard:**
   - Click **📊 Personal Progress Dashboard** from Home or Mode Selection.
   - Verify counts (1 HR, 1 Technical, 2 Total), averages, best/latest scores, charts, HR vs Technical comparison, observations/recommendations, and Interview History detail inspector.
5. **Persistent Idempotency Across Server Restart:**
   - Stop Streamlit (`Ctrl+C`) and restart it with the same command above.
   - Log back in as Account A and confirm your 2 completed sessions persist with zero duplicates.
6. **User Isolation:**
   - Log out → log in as **Account B** → open **Personal Progress Dashboard**.
   - Confirm Account B sees **No Completed Interviews Yet** (none of Account A's records).
7. **Read-Only Database Inspection (does NOT modify data):**
   ```powershell
   C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -c "import sqlite3; c=sqlite3.connect('file:data/interviewsense.db?mode=ro', uri=True); print('integrity:', c.execute('PRAGMA integrity_check;').fetchone()[0]); print('version:', c.execute('PRAGMA user_version;').fetchone()[0]); print('sessions:', c.execute('SELECT session_id, user_id, interview_type, total_score, status, run_id FROM interview_sessions').fetchall()); print('answers_per_session:', c.execute('SELECT session_id, COUNT(*) FROM interview_answers GROUP BY session_id').fetchall()); c.close()"
   ```

---

## 8. Final Testing Status

**Automated status:** `PASS` (131/131 `unittest` tests + 7/7 standalone scripts passed).  
**Manual hardware/browser verification:** Pending user check on Windows 11 laptop using the checklist above.
