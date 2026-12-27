# MindMitra — Complete Features Specification

**Branch:** `feature/openai-realtime-voice`  
**Last updated:** 2026-12-27  
**Disclaimer:** MindMitra is a non-clinical mental-wellness screening and support prototype. It does **not** diagnose conditions, prescribe treatment, or replace a doctor, psychologist, counselor, or emergency service.

---

## Status Legend
- **VERIFIED** — Implemented and covered by passing automated tests (unit, HTTP E2E, and/or Playwright Chromium).
- **IMPLEMENTED (NOT LIVE-TESTED)** — Code and mocked tests complete; live external service call intentionally withheld pending explicit approval/credentials.
- **OPTIONAL / CONFIG-GATED** — Disabled by default; enabled via server-side environment variables.

---

## 1. Age-Adaptive Screening & Deterministic Scoring

| Feature | Behavior | Status |
|---|---|---|
| Age routing (`/api/track`) | Ages 5–12 → trusted-adult referral (`child`, no questionnaire). Ages 13–17 → `teen` (PHQ-9). Ages 18–59 → `adult` (PHQ-9). Ages 60–120 → `older` (GDS-15). Invalid/out-of-range ages return `400`. | **VERIFIED** |
| PHQ-9 scoring | 9 items scored `0–3` (total `0–27`). Cut-offs: `0–4` minimal (level 0), `5–9` mild (level 1), `10–14` moderate (level 2), `15–27` severe (level 3). | **VERIFIED** |
| GDS-15 scoring | 15 yes/no items keyed against `GDS_KEYED` (total `0–15`). Single validated cut-off: `0–4` minimal (level 0), `5–15` positive screen (level 2). | **VERIFIED** |
| Context risk factors | 7 context fields (`weeks >= 4`, `sleep == poor`, `support == none`, `substance == yes`, `history == yes`, `function == struggling`, plus `trigger` tips). **3+ risk factors** raise a mild/moderate level (1 or 2) by **+1 step** (never lowers). | **VERIFIED** |
| Trend tracking | Compares current score to previous check-in on the **same questionnaire** (PHQ-9 and GDS-15 are never mixed). Meaningful change: PHQ-9 `±5`, GDS-15 `±2`. Reliable change: PHQ-9 `±6`, GDS-15 `±4` (raises level 1 or 2 by +1 step, capped at one step total). | **VERIFIED** |
| Strict input validation | Rejects malformed JSON, non-dict `context`, booleans in `age`/`answers`, out-of-range scores/ages, and bodies > 64 KB (`400` / `413`). | **VERIFIED** |

---

## 2. Safety Monitoring & Crisis Response

| Feature | Behavior | Status |
|---|---|---|
| Pre-screening safety question | Explicit yes/no self-harm check before questions. Answering `Yes` sets `crisis = true` and `level = 3` (severe) and immediately displays Tele-MANAS (`14416` / `1800-89-14416`) and emergency (`112`). | **VERIFIED** |
| PHQ-9 Item 9 crisis flag | Any answer `> 0` sets `crisis = true` and raises level to at least `2`. | **VERIFIED** |
| Rule-based text safety monitor (`modules/safety.py`) | Scans optional note (`/api/check_text` & `/api/assess`) across **English**, **Telugu script**, and **Tinglish** (Telugu typed in English letters). Returns `none` / `medium` / `high`. Optional note is **never stored or logged**. | **VERIFIED** |
| Prompt-injection override detection | `has_classifier_override()` flags common phrases attempting to bypass or override safety classification inside voice transcripts. | **VERIFIED** |
| High-risk voice/bot exclusion | Level 0, 1, **3**, crisis results, and users under 18 do **not** receive the AI voice assistant card so high-risk users go straight to qualified human/emergency care. | **VERIFIED** |

---

## 3. Multilingual & Plain-Language Experience

| Feature | Behavior | Status |
|---|---|---|
| English & Telugu parity | All UI text lives in `data/en.json` and `data/te.json` with identical keys, matching `{placeholders}`, Telugu Unicode validation, and instant switching on any screen. | **VERIFIED** |
| Plain-language guardrails | Automated `test_plain_language.py` enforces ≤ 20 words per sentence, zero banned jargon words, and Flesch-Kincaid grade ≤ 6 for English copy. | **VERIFIED** |
| Visual feedback | Inline SVG score meter, *What shaped your result* highlighted factor panel, and SVG longitudinal score chart across check-ins. | **VERIFIED** |
| Responsive & accessible UI | Tested on desktop (`1280×800`) and mobile (`390×844`) with zero horizontal overflow, keyboard focus indicators, `aria-live`, `aria-pressed`, `aria-label`, and `role="alert"`. | **VERIFIED** |

---

## 4. In-App Guided Support (Non-AI)

| Feature | Behavior | Status |
|---|---|---|
| Scripted next-step exercise | Available for non-crisis Level 2–3 results. Lets users pick one small step (*small task*, *contact someone I trust*, *pause and rest*). Clearly disclosed as non-live and unsaved. | **VERIFIED** |
| Browser read-aloud | Uses device `speechSynthesis` (`en-IN` / `te-IN`) with Stop button and graceful fallback when unavailable. | **VERIFIED** |

---

## 5. OpenAI Realtime Voice Assistant (WebRTC)

| Feature | Behavior | Status |
|---|---|---|
| Modular provider interface (`modules/openai_realtime.py`) | `VoiceProvider` ABC with `OpenAIRealtimeProvider` using GA `POST /v1/realtime/client_secrets` (no deprecated beta headers). | **VERIFIED** |
| Model & voice allowlist | Defaults to `gpt-realtime-2.1`, transcription `gpt-4o-mini-transcribe`, voice `marin`. Configurable allowlist via `OPENAI_REALTIME_ALLOWED_MODELS`. | **VERIFIED** |
| Ephemeral client credentials | `POST /api/voice/realtime-token` returns only short-lived `ek_...` tokens; permanent `OPENAI_API_KEY` never reaches frontend code or browser responses. | **VERIFIED** |
| Direct WebRTC voice UI (`static/realtime-voice.js`) | Native speech-to-speech with `semantic_vad` interruption/barge-in, mic permission check, mute/unmute, duration timer, animated orb states, autoplay/fallback audio hardening, and clean disconnect/cleanup. | **VERIFIED (UI/mocked)** / **IMPLEMENTED (NOT LIVE-TESTED)** |
| Fail-closed sideband safety monitor | Backend connects to `wss://api.openai.com/v1/realtime?call_id=...`, scans completed transcripts with deterministic safety rules, sends `response.cancel` and halts session on crisis/override, and fails closed (`503`) if monitoring drops. | **VERIFIED (mocked)** |
| Simulated Preview mode | When live voice is disabled (or in `MINDMITRA_PUBLIC_DEMO=1`), eligible adult Level-2 non-crisis cards show a clearly labeled **Simulated preview** (`Try sample turn`, `Test safety stop`, mute/unmute, timer) with zero OpenAI API calls. | **VERIFIED** |
| Explicit, revocable consent | Versioned consent (`v2-openai-realtime`) recorded via `POST /api/voice-consent` and revocable anytime via `POST /api/voice-consent/revoke` (deletes unused capability token immediately). | **VERIFIED** |
| Adult-only age assurance (`modules/age_assurance.py`) | Self-reported age never unlocks live voice. Fails closed via `NullAgeAssuranceProvider` unless a real `SignedAssertionAgeVerifier` (HMAC-SHA256 gateway secret ≥ 32 chars) or trusted extension is configured. | **VERIFIED** |
| Rate limiting & origin allowlist | Sliding-window rate limit per IP (`MINDMITRA_VOICE_RATE_LIMIT_PER_MINUTE`) and exact `Origin` matching on all voice endpoints. | **VERIFIED** |
| Zero transcript/audio storage | No raw audio or full conversation transcripts are persisted in SQLite or logs. | **VERIFIED** |

---

## 6. Authentication, Ownership & Privacy

| Feature | Behavior | Status |
|---|---|---|
| Anonymous mode (default) | No names, phone numbers, or accounts required for local screening; results use a random browser UUID and users can delete all saved scores via `POST /api/delete`. | **VERIFIED** |
| Optional account auth (`modules/auth.py`) | Real server-side accounts with `hashlib.scrypt` password hashing, random per-user salts, opaque SHA-256-hashed session cookies (`mm_session`, `HttpOnly`, `SameSite=Lax`, `Secure` in prod), expiry cleanup, and logout. | **VERIFIED / OPTIONAL** |
| Ownership enforcement | Logged-in sessions strictly bind `/api/assess`, `/api/history`, and `/api/delete` to the authenticated `user_id` (ignoring spoofed `uid`s). Setting `MINDMITRA_AUTH_REQUIRED=1` blocks unauthenticated access with `401`. | **VERIFIED** |
| Public demo isolation | `MINDMITRA_PUBLIC_DEMO=1` displays EN/TE synthetic-data warnings and disables both live AI voice and email reminder collection. | **VERIFIED** |

---

## 7. Opt-In Email Reminders

| Feature | Behavior | Status |
|---|---|---|
| Privacy-preserving schema (`modules/reminders.py`) | `reminders` table stores ONLY `token`, `email`, `lang`, and `due_ts` (no `uid`, no scores, no answers). | **VERIFIED** |
| Console / outbox mode (default) | Writes reminder emails safely as text files to `outbox/` without sending external email. | **VERIFIED** |
| Hardened SMTP sender | Supports STARTTLS and SSL (`SMTP_USE_SSL`), configurable timeouts, bounded retries with exponential backoff, duplicate prevention (delete-on-send), and separate `reminder_delivery_status` table keyed by `SHA-256(token)`. | **VERIFIED / CONFIG-GATED** |
| Unsubscribe link | `/api/unsubscribe` deletes the token and responds identically for unknown tokens so it reveals nothing. | **VERIFIED** |

---

## 8. Shared State, Observability, Backups & Security Hardening

| Feature | Behavior | Status |
|---|---|---|
| Redis shared state (`modules/shared_state.py`) | Pluggable `RedisRateLimiter` and `RedisMonitorStore` for multi-worker deployments (2s timeouts, fails closed on Redis outage). Automatic safe in-memory mode when `MINDMITRA_REDIS_URL` is unset and `MINDMITRA_REQUIRE_REDIS=0`. | **VERIFIED (mocked)** / **OPTIONAL** |
| Health & readiness endpoints | `/healthz` (`200 ok`) and `/readyz` (verifies SQLite + shared-state backend, returns `uptime_seconds`, `rate_limiter`, or `503` on failure). | **VERIFIED** |
| Structured redacted logging & alerts (`modules/observability.py`) | Single-line JSON logs scrubbing API keys, Bearer headers, secrets, tokens, nonces, and emails. Non-blocking webhook alerting (`MINDMITRA_ALERT_WEBHOOK_URL`). | **VERIFIED** |
| Encrypted SQLite backups & restore (`scripts/backup_db.py`) | Online `.backup()`, `PRAGMA integrity_check`, Fernet encryption (`MINDMITRA_BACKUP_KEY`), off-host copy, retention policy (never deletes the last valid backup), atomic verified `--restore`, and Task Scheduler / cron `--schedule-help`. | **VERIFIED** |
| HTTP security headers & CSP | `Content-Security-Policy` (no `'unsafe-eval'`), `Permissions-Policy` (`microphone=(self)`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, conditional HSTS, `Cache-Control: no-store` on `/api/voice*` and `/api/assess`, and 64 KB body cap. | **VERIFIED** |
| CI/CD pipeline (`.github/workflows/tests.yml`) | Runs `pip check`, `pip-audit`, frontend syntax & unit tests, `compileall`, JSON validation, `pytest`, Playwright Chromium E2E against a live CI server, and uploads screenshot/log artifacts on Ubuntu & Windows. | **VERIFIED (locally)** |
| Dependency audit | `pip-audit` reports zero known vulnerabilities in `requirements.txt`. | **VERIFIED** |

---

## 9. Pending External / Approval-Gated Items

See [`docs/REMAINING_EXTERNAL_BLOCKERS.md`](REMAINING_EXTERNAL_BLOCKERS.md) for the full list:
- Authorized live OpenAI Realtime audio smoke test (English & Telugu).
- Real upstream IdP / age-assurance gateway integration.
- Production HTTPS hosting, managed Redis, secret manager, and scheduled backups.
- Clinical/counselor review, official PHQ-A wording for teens, and legal/policy sign-off.
- Approval to remove inactive legacy Gemini files (`modules/gemini_services.py`, `scripts/gemini_smoke_test.py`, `tests/test_gemini_*.py`, `static/voice-pcm.js`).
