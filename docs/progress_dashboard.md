# InterviewSense AI — Personal Progress Dashboard (Phase 5)

This document explains the Personal Progress Dashboard added in Phase 5, built directly on top of the Phase 2 SQLite database, Phase 3 authentication, and Phase 4 interview history service.

---

## Architecture & Files

```text
src/interviewsense/services/progress_dashboard.py   # Pure calculation, aggregation, chart data & insight logic
src/interviewsense/ui/progress_dashboard.py         # Streamlit + Altair dashboard UI & detail inspector
tests/test_progress_dashboard.py                    # 20+ automated unit & AppTest checks
```

Navigation hooks (minimal edits only):
- `app.py`: protected route `'progress_dashboard'` (gated behind `enforce_authentication()`).
- `src/interviewsense/ui/landing.py`: **📊 Personal Progress Dashboard** button inside `home_hero`.
- `src/interviewsense/ui/mode_selection.py`: **📊 Personal Progress Dashboard** button below mode cards.

No new database tables, dummy records, or changes to scoring/evaluation/PDF code were introduced.

---

## Data Retrieval & User Isolation

- Calls `get_user_interview_history(user_id=uid, status="completed")` from Phase 4, where `uid` is strictly resolved via `get_current_user_id()` (never from UI inputs).
- Excludes `in_progress` and `cancelled` sessions from all dashboard KPIs, charts, comparisons, and insights.
- Deduplicates sessions by `session_id` before computing metrics so repeated records can never be double-counted.
- Inspecting an individual interview calls `get_owned_interview_details(session_id)`, which verifies ownership through Phase 4's `get_user_interview_details()` and Phase 3's `check_record_ownership()`.

---

## Statistics & Calculation Methods

- **Overall Statistics:** Total completed, HR count, Technical count, average score (non-NULL scores only, rounded to 1 decimal), best score, and most recent completed score (`N/A` if NULL or empty).
- **NULL-score handling:** Missing (`NULL`) scores are excluded from averages, best scores, score distribution bins, trend lines, and attempt comparisons — never treated as `0`.
- **HR vs Technical Comparison:** Computes separate count, scored count, average, and best score per type. Marks `can_compare = True` only when both types have at least one scored completed interview.
- **Previous-Attempt Comparison:** Compares the latest two scored completed attempts chronologically (overall, HR, and Technical separately), returning `previous_score`, `latest_score`, `score_difference`, and `trend` (`improved`, `declined`, `unchanged`, or `insufficient_data`).

---

## Charts & Comparisons

Built with **Altair** (dark transparent theme with interactive tooltips, chronological `attempt` ordering):
1. **Overall Interview Score Trend** (color-coded HR cyan vs Technical purple).
2. **HR Interview Score Trend**.
3. **Technical Interview Score Trend**.
4. **Completed Interviews by Type** & **Score Distribution** (`0–39`, `40–59`, `60–74`, `75–89`, `90–100`).
5. **HR vs Technical Average & Best Score Grouped Bar Chart** (shown only when both types have scored data).

When data is missing or insufficient for a chart or comparison, an informative message is displayed instead of placeholder or zeroed values.

---

## Personalised Insights

`generate_progress_insights()` produces two clearly separated sections strictly from stored SQLite data:
- **Observations:** attempt-over-attempt score delta, 3-attempt trend/consistency, HR vs Technical average gap, practice balance, and recurring themes parsed from real `interview_answers.feedback` lines (`What Went Well:`, `What to Improve:`, `Areas to Improve:`, `Missing Points:`).
- **Recommendations:** targeted practice suggestions tied directly to those observations.

No external AI model or fabricated statements are used.

---

## Empty-State Handling

New users with zero completed interviews see a friendly **No Completed Interviews Yet** panel with a button to start their first interview — no exceptions, blank charts, or misleading zero-performance metrics.

---

## Running All Tests

```powershell
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m unittest tests/test_database.py tests/test_auth.py tests/test_interview_history.py tests/test_progress_dashboard.py -v
```
