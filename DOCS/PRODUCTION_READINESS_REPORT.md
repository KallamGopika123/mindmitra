# MindMitra — Production Readiness Report

**Branch:** `feature/openai-realtime-voice`  
**Date:** 2026-12-27  
**Local Server:** `http://127.0.0.1:5000` (Flask dev server; Simulated Preview mode active)  
**Overall Honest Completion Estimate:** **82%** (all code, security hardening, dependency audit, DB backup utility, unit tests, HTTP E2E tests, and Playwright Chromium browser tests are complete; live paid OpenAI Realtime audio testing, real upstream age-assurance/IdP integration, and legal/clinical/deployment approvals remain external blockers).

---

## 1. Initial Defects Found

1. **Obsolete standalone `API_KEY` file present in project root** (untracked, ignored by `.gitignore`, redundant after migration to `.env`).
2. **Missing genuine age-assurance adapter interface** — only a raw Flask extension hook existed with no production-ready signed assertion verifier.
3. **Missing consent revocation endpoint** — affirmative consent could be recorded, but there was no explicit `POST /api/voice-consent/revoke` route to invalidate an unused capability token.
4. **No OpenAI Realtime model allowlist** — any regex-matching model ID could be passed via env var.
5. **Missing CSP, `Permissions-Policy`, HSTS, and explicit cookie security flags** in `app.py`.
6. **No SQLite online backup utility** or production configuration validator.
7. **Inline `style="display:inline-flex"` bug on `#voiceActiveControls`** in `static/index.html` — caught by **Playwright**! It overrode the browser's `[hidden]` attribute, keeping `Mute mic` / `End chat` visible even after a crisis safety stop.
8. **`.voice-orb.crisis` CSS class collision** in `static/index.html` — caught via **visual screenshot inspection** of `pw_04_result_mobile.png`. The generic `.crisis` card rule overrode `.voice-orb`'s `border-radius: 50%`, `padding`, and `border-left` (turning the circular orb into a rounded square). Fixed by explicitly resetting circle geometry on `.voice-orb.crisis,.voice-orb.error`.
9. *(Fixed in prior QA pass)* `POST /api/assess` returned HTTP `500` on non-dict `context` or malformed edge types.

---

## 2. Changes Implemented

### Phase 1 — API Key & Secret Management
- Confirmed zero runtime code reads the standalone `API_KEY` file; confirmed `OPENAI_API_KEY` is safely present in gitignored `.env` (format validated without printing any secret).
- **Deleted** the obsolete standalone `API_KEY` file (`API_KEY_FILE_EXISTS: False`).
- Hardened `.gitignore` with `*.pem`, `*.p12`, `*.pfx`, `credentials.json`, `secrets.*`, and `backups/` in addition to `.env`, `.env.*`, `!.env.example`, `API_KEY`, `API key*`, `api_key*`, `*.key`, `*.db`, `.venv/`, `.pytest_cache/`.
- **Key Rotation Instructions (for any key ever shared outside this machine):**
  1. Generate a new project key in the OpenAI dashboard (scoped to Realtime only, with monthly spend cap).
  2. Update `OPENAI_API_KEY=` in your local ignored `.env` or production secret manager (Azure Key Vault / App Settings).
  3. Revoke the old key immediately in the OpenAI dashboard.
  4. Never commit `.env` or paste keys into chat/issues.

### Phase 2 — Authentication & Age Assurance
- Created [`modules/age_assurance.py`](../modules/age_assurance.py):
  - `AgeAssuranceProvider` ABC (never accepts self-declared age as verified).
  - `NullAgeAssuranceProvider` fail-closed default.
  - `SignedAssertionAgeVerifier`: constant-time HMAC-SHA256 verification of `X-MindMitra-Age-Assertion` header (`sub`, `verified_adult: true`, `iat`, `exp`, max TTL, optional `iss`), failing closed if unconfigured, missing, expired, future-dated, tampered, or malformed.
  - `build_age_assurance_verifier_from_env()` loads only when `MINDMITRA_AGE_ASSURANCE_PROVIDER=signed_assertion` and `MINDMITRA_AGE_ASSURANCE_SECRET` is ≥ 32 chars.
- Added `revoke_result_consent()` in [`modules/voice_chat.py`](../modules/voice_chat.py) and `POST /api/voice-consent/revoke` in [`app.py`](../app.py) (origin-checked, `Cache-Control: no-store`).

### Phase 3 — OpenAI Realtime Security Hardening
- Added `DEFAULT_ALLOWED_REALTIME_MODELS` allowlist in [`modules/openai_realtime.py`](../modules/openai_realtime.py) and enforcement via `OPENAI_REALTIME_ALLOWED_MODELS` in [`modules/voice_chat.py`](../modules/voice_chat.py).
- Verified zero API keys appear anywhere in frontend files (`static/*`, `data/*`).
- Preserved single-use ephemeral token issuance, origin allowlist, rate limiting, consent check, age-assurance gate, and fail-closed sideband safety monitoring.
- Zero billable OpenAI API calls were made.

### Phase 4 — Automated Browser Testing (Playwright Chromium)
- Installed Playwright + Chromium (`161.0.8219.4`) inside `.venv`.
- Created [`tests/e2e_playwright.py`](../tests/e2e_playwright.py) covering: landing page, demo-button absence, keyboard Tab focus, EN↔TE switching, adult PHQ-9 screening, XSS injection probe in optional note, results/meter/helplines, voice consent enforcement, Simulated Preview active/mute/unmute/crisis-stop transitions, mobile (`390x844`) horizontal-overflow check, progress screen, delete-data cleanup, teen (`age=16`) voice-card exclusion, console errors, page errors, and bad HTTP responses.
- Fixed the `#voiceActiveControls` `[hidden]` CSS override bug caught by Playwright and the `.voice-orb` mobile circle fix caught by screenshot review.
- Confirmed CSP blocks `'unsafe-eval'` in real Chromium (no eval permitted).

### Phase 5 — Production Configuration, Backups & Dependency Audit
- Added `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = "Lax"`, `SESSION_COOKIE_SECURE` (auto-enabled when `MINDMITRA_ENV=production` or `MINDMITRA_FORCE_HTTPS=1`).
- Added `Content-Security-Policy`, `Permissions-Policy` (`microphone=(self)` only), and `Strict-Transport-Security` (when HTTPS) alongside `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `/api/voice*` and `/api/assess`.
- Added `validate_production_config()` and safe `MINDMITRA_HOST`/`MINDMITRA_PORT` startup controls (`debug=False` hardcoded).
- Created [`scripts/backup_db.py`](../scripts/backup_db.py) using SQLite's online `.backup()` API + `PRAGMA integrity_check`.
- Ran `pip-audit` against `requirements.txt`: **`No known vulnerabilities found`**.

---

## 3. Files Created, Modified, or Removed

- **Created:**
  - `modules/age_assurance.py`
  - `scripts/backup_db.py`
  - `tests/test_production_readiness.py`
  - `tests/e2e_playwright.py`
  - `docs/PRODUCTION_READINESS_REPORT.md`
- **Modified:**
  - `app.py`
  - `modules/openai_realtime.py`
  - `modules/voice_chat.py`
  - `static/index.html`
  - `.gitignore`
  - `.env.example`
- **Removed:**
  - `API_KEY` (obsolete standalone key file; key safely lives in ignored `.env`)

---

## 4. Exact Test & Verification Results

| Check | Result |
|---|---|
| `pip check` | **PASS** — `No broken requirements found.` |
| `pip-audit --requirement requirements.txt` | **PASS** — `No known vulnerabilities found` |
| `python -m compileall -q app.py send_reminders.py purge_followups.py modules scripts tests` | **PASS** — Exit `0` |
| `node tests/check_frontend_syntax.cjs` | **PASS** — Inline script + `static/realtime-voice.js` valid |
| `node tests/test_realtime_frontend.cjs` | **PASS** — Controller unit tests passed |
| `python -m pytest -q` | **PASS** — **238 passed, 1 skipped** (4.01s; skipped is opt-in `test_gemini_live.py`) |
| `tests/e2e_playwright.py` (Chromium) | **PASS** — **25/25 passed, 0 failed** (0 console errors, 0 page errors, 0 HTTP ≥400) |
| Live HTTP E2E (`qa_e2e.py` on `http://127.0.0.1:5000`) | **PASS** — **47/47 passed, 0 failed** |
| `scripts/backup_db.py` smoke test | **PASS** — `integrity_check=ok` |
| Secret scan & `git ls-files` check | **PASS** — 0 real secrets leaked; only fake sentinel strings in test files; no secret/DB files tracked; `API_KEY` deleted |

---

## 5. Remaining Blockers (Require User / External Approval)

1. **Real upstream age-assurance & user authentication:** `SignedAssertionAgeVerifier` is implemented and tested, but no production IdP/age-verification gateway is issuing signed assertions yet. Live voice stays fail-closed until connected.
2. **Authorized live OpenAI Realtime audio test (English & Telugu):** Not executed to avoid unapproved billable API calls. Requires flipping `MINDMITRA_WEB_VOICE_ENABLED=1`, `MINDMITRA_OPENAI_TERMS_APPROVED=1`, `MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT=1`, setting `MINDMITRA_ALLOWED_ORIGINS`, configuring the age verifier, and running a user-initiated smoke test with synthetic speech.
3. **Production hosting, HTTPS & distributed state:** Deploy behind HTTPS + Gunicorn/WSGI (not Flask dev server), enable backups on a schedule, and migrate the in-memory rate limiter & sideband monitor registry to Redis before horizontal scaling.
4. **Clinical / legal / privacy sign-off:** Plain-language wording, Telugu translations, crisis phrase lists, OpenAI usage policies, and under-18 requirements must be reviewed before any real-user pilot.
5. **Legacy Gemini files cleanup:** `modules/gemini_services.py`, `scripts/gemini_smoke_test.py`, `tests/test_gemini_live.py`, `tests/test_gemini_smoke_test.py`, and `google-genai` in `requirements.txt` remain inactive pending approval to retire them.

---

## 6. Production Deployment Checklist

- Set `MINDMITRA_ENV=production`, `MINDMITRA_FORCE_HTTPS=1`, `MINDMITRA_HOST=0.0.0.0` (behind reverse proxy), and `MINDMITRA_DB=/persistent/screening.db`.
- Store `OPENAI_API_KEY` and `MINDMITRA_AGE_ASSURANCE_SECRET` in a secret manager (never `.env` in production repos).
- Set `MINDMITRA_ALLOWED_ORIGINS` to exact `https://` origin(s).
- Run `gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 --threads 8 app:app`.
- Schedule `scripts/backup_db.py` daily to encrypted off-host storage.
- Verify `/healthz` (`200`), `/readyz` (`200`), and `app.validate_production_config() == []` before opening traffic.
