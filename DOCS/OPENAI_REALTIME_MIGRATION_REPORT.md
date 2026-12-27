# MindMitra — OpenAI Realtime API Migration Report

**Branch:** `feature/openai-realtime-voice`  
**Date:** 2026-12-27  
**Preview URL:** `http://127.0.0.1:5000` (local Flask development server; Simulated Preview mode active)  
**Scope note:** MindMitra is a non-clinical mental-wellness screening and support prototype, not a clinically validated product.

---

## 1. Overall Completion Status

| Area | Status | Notes |
|---|---|---|
| Core screening, PHQ-9, GDS-15, risk classification, trends, reminders, SQLite | **COMPLETE AND VERIFIED** | All existing tests pass unchanged |
| Secure API key handling & `.gitignore` hardening | **COMPLETE AND VERIFIED** | `API_KEY` and `.env` ignored; key never exposed to client or logs |
| OpenAI Realtime backend (`client_secrets` + rate limiting + fail-closed gates) | **COMPLETE AND VERIFIED** | Verified with mocked HTTP responses; no unapproved paid calls made |
| Server-side sideband monitoring (`wss://api.openai.com/v1/realtime?call_id=...`) | **COMPLETE AND VERIFIED** | Verified with mocked sideband WebSocket (crisis cancel + fail-closed 503) |
| Voice UI redesign (WebRTC client + Simulated Preview mode) | **PARTIALLY COMPLETE** | JS syntax check and Node unit tests passed; automated Chrome preview walkthrough blocked because Chrome remote debugging (`DevToolsActivePort`) was not enabled |
| Live OpenAI Realtime audio call (end-to-end paid WebRTC) | **IMPLEMENTED BUT NOT LIVE-TESTED** | Intentionally not executed without explicit user authorization and approval gates |
| Telugu Realtime voice speech quality | **IMPLEMENTED BUT NOT LIVE-TESTED** | Translations, script checks, and session payload instructions verified; live audio quality requires authorized smoke test |
| Production age assurance & authentication | **BLOCKED** | External age-assurance provider (`mindmitra_age_assurance_verifier`) and user authentication are not yet deployed |

---

## 2. Baseline Test Results

Run prior to modifications on `.venv\Scripts\python.exe`:

- `pytest -q`: **233 passed, 1 skipped** (7.92s)
- `node tests/check_frontend_syntax.cjs`: **Validated 1 inline script(s).**

## 3. Final Test Results

Run after all migration changes:

- `pytest -q`: **221 passed, 1 skipped** (8.19s)
  - 33 comprehensive OpenAI Realtime, security, consent, sideband monitoring, fail-closed, rate-limiting, and public-demo tests in `tests/test_voice_chat.py`
  - 188 preserved core/API/risk/safety/i18n/plain-language/trend/visual/reminder/privacy tests
  - 1 opt-in live test skipped (`tests/test_gemini_live.py`, legacy Gemini smoke test)
- `node tests/check_frontend_syntax.cjs`: **Validated 1 inline script(s) and `static/realtime-voice.js`.**
- `node tests/test_realtime_frontend.cjs`: **Frontend Realtime voice controller tests passed.**
- `python -m compileall -q app.py modules tests`: **Passed (exit 0).**
- Translation JSON validation (`data/en.json`, `data/te.json`): **JSON OK.**
- Plain-language reading grade check (`tests/test_plain_language.py`): **Passed** (sentences <= 20 words, no banned jargon, Flesch-Kincaid grade <= 6).

---

## 4. Backend Changes

- Created [`modules/openai_realtime.py`](../modules/openai_realtime.py):
  - Clean `VoiceProvider` abstract base class for future provider modularity.
  - `OpenAIRealtimeProvider` implementing generally available `POST https://api.openai.com/v1/realtime/client_secrets` (no deprecated beta headers).
  - Defaults to `gpt-realtime-2.1`, transcription model `gpt-4o-mini-transcribe`, voice `marin` (configurable via env).
  - `semantic_vad` turn detection with `interrupt_response: true` for natural barge-in.
  - Strict validation of provider responses (rejects missing tokens, expired timestamps, or permanent-key echo).
  - Bounded timeouts (5s connect / 15s total) and exponential-backoff retries on transient `502`/`503`/`504`/network errors only.
  - `SidebandMonitor` + `SessionMonitorRegistry` connecting server-side to `wss://api.openai.com/v1/realtime?call_id=...` to scan user and AI transcripts with deterministic safety rules (`modules/safety.py`). Sends `response.cancel` and stops sessions on crisis or prompt-override detection. **Fails closed** when monitoring cannot connect or drops.
- Refactored [`modules/voice_chat.py`](../modules/voice_chat.py):
  - Replaced Gemini service calls with `OpenAIRealtimeProvider`.
  - Retained single-use, hashed, expiring SQLite capability tokens, explicit consent versioning (`v2-openai-realtime`), and `delete_for_uid` cleanup.
  - Added bounded in-memory `SlidingWindowRateLimiter`.
  - Added `voice_status()`, `preview_enabled()`, `create_realtime_credentials()`, `start_session_monitoring()`, `get_monitor_status()`, `check_transcript_safety()`, and `stop_session_monitoring()`.
  - Updated English and Telugu system instructions to enforce AI identity, non-clinical limits, score immutability, and crisis escalation (Tele-MANAS `14416`, emergency `112`).
- Updated [`app.py`](../app.py):
  - Replaced legacy `flask-sock` `/api/voice-session` audio WebSocket with REST endpoints:
    - `GET /api/voice/status`
    - `POST /api/voice/realtime-token`
    - `POST /api/voice/monitor/start`
    - `POST /api/voice/monitor/status`
    - `POST /api/voice/monitor/check`
    - `POST /api/voice/monitor/stop`
  - Extended `GET /api/ui` with `voice_preview_available`, `voice_mode`, `voice_provider`, `voice_model`, and `voice_reason` while preserving `voice_enabled` fail-closed semantics.
  - Added HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `/api/voice*`).

---

## 5. Frontend Changes

- Created [`static/realtime-voice.js`](../static/realtime-voice.js):
  - `MindMitraVoiceController` supporting both **Live WebRTC** (direct `RTCPeerConnection` + `oai-events` data channel to `https://api.openai.com/v1/realtime/calls` using only short-lived `ek_...` tokens) and **Simulated Preview** mode.
  - Handles mic permission, mute/unmute, duration timer, retry on transient SDP failure, defense-in-depth transcript checking, monitor polling, crisis takeover, and complete resource cleanup (`stop()`, language switch, data deletion, `beforeunload`).
  - Zero permanent API keys or secrets anywhere in frontend assets.
- Updated [`static/index.html`](../static/index.html):
  - Redesigned responsive, accessible voice card matching MindMitra's teal palette.
  - Clear AI identity badge (`AI assistant · Not a doctor`), mode badge (`Live AI voice` vs. `Simulated preview`), animated listening/speaking/connecting/muted/crisis orb, mic status dot, duration timer, `Start voice chat`, `Mute mic`/`Unmute mic`, `End chat`, ephemeral live captions container, and crisis alert takeover box.
  - Interactive preview-only buttons (`Try sample turn`, `Test safety stop`) visible exclusively during Simulated Preview mode.
- Updated [`data/en.json`](../data/en.json) and [`data/te.json`](../data/te.json):
  - Replaced all Google Gemini user copy with OpenAI Realtime / plain-language English and matching Telugu script.

---

## 6. Realtime API Architecture

```text
User completes PHQ-9 / GDS-15 screening
        |
        v
Existing deterministic scoring & risk engine (app.py)
        |
        v
Age 18+ (server-verified) + Level 2 + Non-Crisis gate
        |
        v
Explicit affirmative consent (POST /api/voice-consent)
        |
        v
POST /api/voice/realtime-token (origin-checked, rate-limited, single-use token)
        |
        v
Flask calls POST https://api.openai.com/v1/realtime/client_secrets (OPENAI_API_KEY stays server-side)
        |
        v
Browser connects mic/speaker directly via WebRTC to https://api.openai.com/v1/realtime/calls (ephemeral ek_ token)
        |
        +---> Backend attaches sideband WebSocket monitor (wss://api.openai.com/v1/realtime?call_id=...)
              - Scans completed transcripts with deterministic safety rules
              - Sends response.cancel + halts session on crisis/override
              - Fails closed (HTTP 503 / stop) if monitoring is unavailable
```

---

## 7. Security & Privacy Improvements

- Permanent `OPENAI_API_KEY` stays strictly server-side; response validation rejects any credential resembling a permanent key (`sk-proj-...`).
- `.gitignore` now protects `API_KEY`, `API key*`, `api_key*`, `*.key`, `.env`, `.env.*` (except `.env.example`), `*.db`, `.venv/`, and `.pytest_cache/`.
- Rate limiting on credential minting (`MINDMITRA_VOICE_RATE_LIMIT_PER_MINUTE`, default `6/min` per IP).
- Origin allowlist enforced on all consent, credential, and monitoring endpoints.
- HTTP hardening headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`).
- Zero raw audio or conversation transcripts persisted in SQLite or written to logs.
- Adult-only (`18+`) voice restriction preserved; teen screening (13–17) remains available without AI voice.
- Fail-closed sideband monitoring and defense-in-depth transcript checks.

---

## 8. API Key Configuration Status

- Local file `API_KEY` was detected as an OpenAI project key format (`sk-proj-...`, 164 characters). **No key value is printed or committed anywhere.**
- Git check confirmed `API_KEY` and `.env` are **untracked** and have **0 hits in Git history**.
- The key was safely copied into gitignored `.env` as `OPENAI_API_KEY` without exposing its contents.
- All approval gates (`MINDMITRA_WEB_VOICE_ENABLED`, `MINDMITRA_OPENAI_TERMS_APPROVED`, `MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT`) remain **`0`** so the app runs safely in Simulated Preview mode.
- **Action recommended:** Remove the standalone `API_KEY` file once you confirm `.env` works, and rotate the key if it was ever shared outside this machine. No paid API call was made during this migration.

---

## 9. Public Preview & Live Voice Status

- **Public Preview Mode (`MINDMITRA_PUBLIC_DEMO=1`):** Strictly blocks live voice (`voice_enabled: false`, `/api/voice/realtime-token` returns `403`). Clearly displays the simulated preview banner and synthetic-data warning.
- **Live Voice Integration:** **IMPLEMENTED BUT NOT LIVE-TESTED.** Requires setting approval gates to `1`, installing a real server-side age-assurance verifier (`mindmitra_age_assurance_verifier`), completing legal/privacy review, and performing an authorized user-initiated smoke test with synthetic speech.
- **English/Telugu Verification:** **Text/payloads COMPLETE AND VERIFIED; live Telugu speech quality IMPLEMENTED BUT NOT LIVE-TESTED.**

---

## 10. Remaining Limitations & Compliance Requirements

1. **No production age assurance or user authentication:** Submitted age is self-reported and never grants live voice tokens without a trusted `mindmitra_age_assurance_verifier` extension.
2. **Legacy Gemini files retained temporarily:** `modules/gemini_services.py`, `scripts/gemini_smoke_test.py`, `tests/test_gemini_live.py`, and `tests/test_gemini_smoke_test.py` remain inactive on disk (along with `google-genai` in `requirements.txt`) so no existing test file was deleted. Remove them together once no longer needed for reference.
3. **In-memory monitoring registry & rate limiter:** Suitable for single-instance deployment; move to shared storage (e.g., Redis) before scaling horizontally across multiple workers.
4. **Clinical & policy review:** Plain-language wording, Telugu translations, crisis phrase lists, and OpenAI usage-policy / under-18 requirements must be reviewed by qualified professionals before any real-user pilot.
5. **No live billing/model availability check performed:** Confirm that `gpt-realtime-2.1` and `gpt-4o-mini-transcribe` are enabled for your OpenAI project when authorizing live tests.

---

## 11. Files Created, Modified, or Removed

- **Created:**
  - `modules/openai_realtime.py`
  - `static/realtime-voice.js`
  - `tests/test_realtime_frontend.cjs`
  - `docs/OPENAI_REALTIME_MIGRATION_REPORT.md`
- **Modified:**
  - `app.py`
  - `modules/voice_chat.py`
  - `static/index.html`
  - `data/en.json`
  - `data/te.json`
  - `.gitignore`
  - `.env.example`
  - `requirements.txt`
  - `README.md`
  - `tests/test_voice_chat.py`
  - `tests/check_frontend_syntax.cjs`
- **Pre-existing uncommitted change preserved:**
  - `modules/gemini_services.py` (inactive legacy file)
- **Removed:** None (existing databases, reports, and legacy test files preserved).

---

## 12. Local Run Instructions

```powershell
.\venv\Scripts\python.exe app.py
# or, if using .venv:
.\.venv\Scripts\python.exe app.py
```

Open **`http://127.0.0.1:5000`**.

To verify health endpoints:
- `GET http://127.0.0.1:5000/healthz` → `{"status":"ok"}`
- `GET http://127.0.0.1:5000/readyz` → `{"status":"ready"}`
- `GET http://127.0.0.1:5000/api/voice/status` → safe non-secret mode/configuration status
