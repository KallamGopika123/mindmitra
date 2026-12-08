# MindMitra Project Audit Report

**Review date:** 2026-12-08  
**Scope:** Current repository source, tests, configuration templates, CI workflow, and deployment documentation  
**Result:** Suitable for a synthetic-data development/academic demonstration only. Not ready for a real-user pilot or production.

## Executive summary

MindMitra is a Flask assessment application with English and Telugu UI, SQLite persistence, scoring/trend rules, crisis messaging, reminders, and an optional browser voice prototype. The browser voice path is disabled by default and is not live-provider verified.

The assessment and supporting application test suite passes locally. A local public-preview configuration responds on loopback and explicitly reports that AI voice is disabled. Neither that preview nor passing mocked provider tests establish clinical safety, account-level Gemini availability, provider permission, adult verification, or production readiness.

## Repository areas reviewed

- Application and routes: `app.py`
- Assessment safety and voice services: `modules/safety.py`, `modules/voice_chat.py`, `modules/gemini_services.py`
- Browser interface and audio capture: `static/index.html`, `static/voice-pcm.js`
- English/Telugu content: `data/en.json`, `data/te.json`
- Configuration and dependencies: `.env.example`, `.gitignore`, `requirements.txt`
- Automated tests and CI: `tests/`, `.github/workflows/tests.yml`
- Product, architecture, privacy, testing, and deployment documentation: `README.md`, `DOCS/`

## Findings

| Severity | Finding | Current control / remaining work |
|---|---|---|
| High | No production identity or genuine age-assurance provider is configured. Browser-supplied UIDs are not authenticated identities. | Voice capability issuance fails closed without a trusted age-verifier extension. History and deletion APIs still require a production authorization design. |
| High | Crisis screening depends on phrase patterns and an LLM classifier; neither is a validated crisis detector. Pattern-based prompt-injection guards cannot cover arbitrary paraphrases. | Common override attempts are blocked and regression-tested. Keep voice disabled pending qualified safety review and stronger controls. |
| Medium | Gemini account access, actual response generation, speech quality, and provider-side retention have not been verified. | Real text requests returned HTTP 503 (`UNAVAILABLE`, high demand) and HTTP 504 (`DEADLINE_EXCEEDED`); the user's latest 2026-12-08 19:00 IST run again returned 503. No request returned generated text. The opt-in audio/provider test remains skipped pending approval and configuration. |
| Medium | No deployed WebSocket ingress limits, proxy/APM redaction, monitoring, or recovery process has been verified. | Deployment requirements are documented; no Azure resource has been provisioned from this workspace. |
| Medium | No institutional/legal/provider approval is evidenced for this consumer mental-health use. | Keep Gemini voice off unless the exact intended use is approved in writing or an appropriate provider is selected. |

No confirmed critical exploitable defect was established by the latest independent review. This is not a security certification or clinical validation.

## Stage status

### Stage 1 - development and academic demonstration

The assessment, result, crisis-resource, localization, and browser UI code is present. The latest full automated suite reported **232 passed, 1 skipped**, with one upstream pytest/AnyIO deprecation warning. The skipped case is the opt-in live Gemini test. Local demonstrations must use fictional data only.

### Stage 2 - live Gemini voice

The backend and UI integration exist, including STT, reply generation, TTS, consent, session bounds, and one-use capability checks. The configured chat model is publicly documented as stable, but real requests returned HTTP 503 (temporary high demand) and HTTP 504 (deadline exceeded) without a response. The user's latest run at 2026-12-08 19:00 IST reproduced the 503 high-demand error. Account access, quota, English/Telugu STT/TTS, latency, billing, and speech quality remain unverified. Voice remains disabled in the shared public-demo configuration.

### Stage 3 - pilot and hosting

An Azure App Service architecture is documented, but no Azure subscription/resource, DNS, authentication provider, age-assurance provider, production database, or approval evidence has been verified. No public deployment was performed.

## Evidence and limits

- `python -m pytest -q`: 232 passed, 1 skipped; exact live-provider status is in [VOICE_AI_TEST_REPORT.md](VOICE_AI_TEST_REPORT.md).
- `python scripts/gemini_smoke_test.py`: live requests using the configured chat model returned HTTP 503 (high demand) and HTTP 504 (deadline exceeded); the user's latest run at 2026-12-08 19:00 IST returned 503; no provider response was received.
- The local preview returned HTTP 200 on `127.0.0.1:5083`; its `/api/ui` response reported voice disabled and the public-preview notice.
- Automated browser coverage is not configured in CI. Manual browser checks are limited to synthetic/local validation.
- This report does not certify compliance with the DPDP Act, provider terms, clinical standards, or any security framework.

See [FINAL_PROJECT_READINESS_REPORT.md](FINAL_PROJECT_READINESS_REPORT.md) for owner actions and readiness classification.
