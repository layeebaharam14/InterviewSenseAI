# InterviewSense AI — User Registration & Secure Authentication (Phase 3)

This document explains the authentication module added in Phase 3, built directly on top of the Phase 2 SQLite foundation (`src/interviewsense/database/`).

> **Scope note:** Phase 3 adds user registration, login, password hashing, session management, logout, and protected-page gating. Interview history saving and progress dashboards belong to Phase 4.

---

## Module Layout

```text
src/interviewsense/auth/
├── __init__.py       # Public re-exports for the auth package
├── passwords.py      # PBKDF2-HMAC-SHA256 hashing, verification, input validators
├── service.py        # register_user, authenticate_user, ownership check helpers
└── session.py        # Streamlit session state, opaque refresh tokens, logout, gating

src/interviewsense/ui/
└── auth.py           # Login page, Registration page, floating Account/Logout bar
```

No second database or duplicate user table was created. All accounts are stored in the existing `users` table inside `data/interviewsense.db` via `add_user()`, `get_user_by_email()`, and `get_user_by_id()`.

---

## Password Security (`passwords.py`)

- **Algorithm:** `PBKDF2-HMAC-SHA256` (`hashlib.pbkdf2_hmac`, standard library)
- **Iterations:** `310,000`
- **Salt:** unique 16-byte cryptographically random salt (`secrets.token_bytes(16)`) per password
- **Encoded format:** `pbkdf2_sha256$<iterations>$<salt_b64>$<derived_key_b64>`
- **Verification:** constant-time comparison via `hmac.compare_digest`
- **Malformed hash handling:** invalid, truncated, or corrupted hashes safely return `False` without crashing or leaking details.
- **Validation rules:**
  - Full name: required, 2–120 characters
  - Email: required, valid email format, normalized to lowercase
  - Password: required, 8–128 characters, at least one letter and one number
  - Confirm password: must match password exactly

Plain-text passwords and `password_hash` values are never logged or displayed.

---

## Authentication Flow & Session Management (`service.py`, `session.py`)

1. **New visitor** lands on the **Login** page (`current_page = 'login'`).
2. **Unauthenticated access protection:** `enforce_authentication()` runs in `app.py` before dispatching to any page. Every page outside `{'login', 'register'}` redirects back to `'login'` when unauthenticated.
3. **Registration:** Validates inputs, hashes the password with a random salt, calls `add_user()`, rejects duplicate emails (case-insensitive), and redirects to Login with a success banner.
4. **Login:** Calls `get_user_by_email(..., include_password_hash=True)`, verifies the hash (spending comparable work on unknown emails via a dummy hash), returns a generic `"Invalid email or password."` message on any failure, and strips `password_hash` before storing the public profile in `st.session_state`.
5. **Active session & browser refresh:** On login, an unforgeable 256-bit random token (`secrets.token_urlsafe(32)`) is stored in a thread-safe server-side registry mapped to `(user_id, resolved_db_path)` and placed in the `auth_session` query parameter. No user ID, email, or password is placed in the URL. On reruns or browser refreshes, the session is verified against the registry and database.
6. **Logout:** Clicking **Logout** in the top-right account bar revokes the server-side token, deletes the `auth_session` query param, clears auth and transient interview session-state keys, and returns to `'login'`.
7. **Account isolation helpers:** `check_record_ownership()`, `require_ownership()`, and `verify_session_ownership()` are ready for Phase 4 multi-user interview history queries. Switching authenticated users in the same session clears transient interview state first.

---

## Running the Automated Tests

```powershell
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m unittest tests/test_auth.py -v
C:\Users\Asus\AppData\Local\Python\pythoncore-3.12-64\python.exe -m unittest tests/test_database.py -v
```

---

## Manual Testing Steps

1. Open http://localhost:8501 — you should see the **Login** page (not the landing hero).
2. Click **Create an Account** to open the **Register** page.
3. Test validation (blank fields, invalid email, short password, mismatched confirmation).
4. Register a real test account (e.g., `Test User`, `test@example.com`, `TestPass123`) — you should be redirected to Login with a green success message.
5. Try registering the same email again (even uppercase) — it should reject duplicates.
6. Try logging in with a wrong password — you should see `"Invalid email or password."`.
7. Log in with the correct password — you should reach the existing **InterviewSense AI** landing page with the **Start Interview** button (leading to HR and Technical interview modes) and your name + **Logout** button in the top-right corner.
8. Refresh the browser tab (`F5`) — you should stay logged in.
9. Click **Logout** — you should return to the Login page and refreshing should keep you logged out.
