# MindMitra — Fixes and Improvements Log

**Branch:** `feature/openai-realtime-voice`  
**Date:** 2026-12-27

## Implemented Engineering Improvements

### 1. Redis-Backed Shared State (`modules/shared_state.py`)
- Replaced standalone in-memory rate limiter with pluggable `RateLimiter` ABC (`InMemoryRateLimiter` for local single-process dev, `RedisRateLimiter` with atomic sorted-set pipeline and 2s connect/read timeouts for multi-worker deployments).
- Replaced in-memory-only sideband monitor state with `SharedMonitorStore` ABC (`InMemoryMonitorStore` / `RedisMonitorStore`), mirroring ONLY ephemeral status, hashed nonces, language, limits, and turn counts — **zero transcripts or audio**.
- Added `UnavailableRateLimiter` so misconfigured or unreachable required Redis (`MINDMITRA_REQUIRE_REDIS=1` or failing `MINDMITRA_REDIS_URL`) **fails closed**.
- Integrated `reload_shared_backends()` into `app.py` and `modules/voice_chat.py`.

### 2. Optional Authentication & User Ownership (`modules/auth.py`, `app.py`)
- Implemented real server-side authentication using stdlib `hashlib.scrypt` with random per-user salts and constant-time `hmac.compare_digest` verification.
- Opaque session tokens (`mm_session` HttpOnly, SameSite=Lax, Secure-in-prod cookie) stored SHA-256-hashed in SQLite with explicit expiry and automatic cleanup.
- Added `/api/auth/register`, `/api/auth/login` (rate-limited), `/api/auth/logout`, and `/api/auth/me`.
- Bound `/api/assess`, `/api/history`, and `/api/delete` to authenticated user IDs whenever a user is logged in (ignoring spoofed `uid`s) or when `MINDMITRA_AUTH_REQUIRED=1` (returning `401` when unauthenticated).
- Preserved local anonymous screening UX when `MINDMITRA_AUTH_REQUIRED=0`.

### 3. Encrypted Backup, Retention & Restore Automation (`scripts/backup_db.py`)
- Upgraded online SQLite backup (`sqlite3.Connection.backup()`) with `contextlib.closing` fix (preventing Windows file-handle leaks caught by pytest!).
- Added **Fernet authenticated encryption** (`MINDMITRA_BACKUP_KEY`, `--encrypt`, `--generate-key`).
- Added atomic verified restoration (`--restore`, decrypt + `PRAGMA integrity_check` before `os.replace()` — never overwrites a valid DB with a bad/wrong-key backup).
- Added retention policy (`--keep-days`, `--keep-count`) that **never deletes the only valid backup**.
- Added optional off-host directory copy (`--offhost-dir` / `MINDMITRA_BACKUP_OFFHOST_DIR`) and Task Scheduler / cron `--schedule-help`.

### 4. Monitoring, Structured Redacted Logging & Alert Hooks (`modules/observability.py`, `app.py`)
- Implemented `JsonRedactingFormatter` automatically scrubbing OpenAI/Gemini/ephemeral keys, Bearer headers, passwords, secrets, nonces, tokens, and email addresses.
- Added non-blocking `emit_alert()` webhook hook (`MINDMITRA_ALERT_WEBHOOK_URL`) stripping sensitive metadata keys.
- Upgraded `/readyz` to verify both SQLite and shared-state backend health, reporting `uptime_seconds` and `rate_limiter` backend name (`503` on outage).

### 5. CI/CD Pipeline (`.github/workflows/tests.yml`)
- Added `pip check`, `pip-audit`, frontend syntax & unit tests, `compileall`, JSON validation, `pytest -q`, Playwright Chromium installation (`--with-deps`), live CI Flask server startup + `tests/e2e_playwright.py`, and artifact upload (`actions/upload-artifact@v4`).

### 6. SMTP Reminder Hardening (`modules/reminders.py`)
- Preserved the exact 4-column `reminders` privacy schema (`token`, `email`, `lang`, `due_ts`).
- Added separate `reminder_delivery_status` table keyed only by `SHA-256(token)` (no email, no `uid`, no health data).
- Added bounded retries with exponential backoff, duplicate prevention, SSL/TLS/timeout configuration (`SMTP_USE_SSL`, `SMTP_TIMEOUT`), and safe console mode default.

### 7. Earlier Fixes Retained
- `POST /api/assess` input validation (`400` instead of `500` on malformed `context`, booleans, out-of-range `age`).
- `static/index.html` `#voiceActiveControls` `[hidden]` override bug fixed.
- `static/index.html` `.voice-orb.crisis` CSS collision fixed (crisp circular orb on mobile).
- `static/realtime-voice.js` WebRTC audio autoplay and `MediaStream` track fallback hardening.
- Obsolete standalone `API_KEY` removed and `.gitignore` hardened.
