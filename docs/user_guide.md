# InterviewSense AI — User Guide

This guide explains how to use every implemented feature of InterviewSense AI.

---

## 1. Register an Account
1. Open http://localhost:8501 — you will see the **Login** screen.
2. Click **Create an Account**.
3. Enter your **Full name**, **Email address**, **Password** (at least 8 characters with at least one letter and one number), and **Confirm password**.
4. Click **Register**. If valid, you are redirected to Login with a confirmation message.

## 2. Log In
1. Enter your registered **Email address** and **Password**.
2. Click **Log In**.
3. You will arrive at the **InterviewSense AI** Home page with your name and a **Logout** button in the top-right corner.
4. Refreshing the browser tab (`F5`) keeps you signed in during the active server session.

## 3. Start an HR / Behavioural Mock Interview
1. From Home, click **Start Interview**.
2. Choose **Start Mock Interview**.
3. Allow **camera** and **microphone** permissions in your browser.
4. For each of the 5 questions:
   - The system displays and speaks the question aloud.
   - After a 3-second countdown, recording starts automatically.
   - Answer clearly while facing the webcam.
5. After the final question, you are taken to the **Final Interview Verdict** page.

## 4. Complete a Technical Interview
1. From Home, click **Start Interview** → **Start Technical Interview**.
2. Select a **Technical Domain**, one or more **Skills**, a **Difficulty Level**, and **Number of Questions** (`3`, `5`, `10`, or `15`).
3. Click **Generate Technical Interview**.
4. For each question, listen to the prompt, wait for the 3-second countdown, and speak during the 15-second recording window.
5. On the **Submission Summary** page, you can play back recorded audio, click **Re-transcribe Audio**, or manually edit/save any answer.
6. Click **Continue to Analysis →** to view your 5-tab Technical Results Dashboard.

## 5. View Results & Download PDF Reports
- Both **HR Results** and **Technical Results** save automatically to your SQLite account history once completed — no extra Save button is needed.
- Refreshing the results page does **not** create duplicate records.
- Click **Download Mock Interview Report (PDF)** (HR) or **Download Technical Report (PDF)** (Technical) to save a formatted report to your device.

## 6. Use the Personal Progress Dashboard & Interview History
1. Click **📊 Personal Progress Dashboard** from the Home page or Mode Selection page.
2. Review your **Overall Statistics** (Total Completed, HR Count, Technical Count, Average Score, Best Score, Most Recent Score).
3. Explore **Performance Trends & Distribution** (Overall, HR, Technical trends, Counts by Type, Score Distribution).
4. Compare modes under **HR vs Technical Comparison** and track changes under **Previous-Attempt Comparison**.
5. Read your data-driven **Observations** and **Recommendations** (plus recurring stored feedback themes when available).
6. Scroll to **Interview History**, pick any session from the dropdown, and expand each question to inspect your submitted answer, score, and feedback.

> Only **completed** interviews belonging to your own account appear in your dashboard and history.

## 7. Log Out
- Click **Logout** in the top-right account bar from any page.
- This clears your session, revokes your session token, and returns you to the **Login** screen.
