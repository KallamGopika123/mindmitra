# MindMitra Test Strategy and Test Cases

**Status:** Draft baseline | **Last updated:** 2026-12-06 | **Automation:** pytest and GitHub Actions

## 1. Test objectives

- Verify scoring and risk rules are deterministic and do not mix instruments.
- Verify API validation, history/deletion, reminder behavior, and note non-persistence.
- Verify English/Telugu structures and safety content remain aligned.
- Verify plain-language constraints and UI chart data.
- Prevent a release from implying clinical validation or safety guarantees not established by tests.

## 2. Test levels

| Level | Current approach |
|---|---|
| Unit | Direct tests of scoring, risk, trend, safety phrase scan, reminder helpers, and chart configuration. |
| API integration | Flask test client with temporary SQLite database. |
| Content/localization | Compare English/Telugu keys, placeholders, scripts, helpline content, and question counts. |
| UI/manual | Browser smoke checks for the consent flow, questionnaire, results, history, and delete behavior. No dedicated automated browser suite is configured. |
| CI/static checks | GitHub Actions runs on Ubuntu and Windows; verifies dependencies, Python compilation, translation JSON, inline JavaScript syntax, and pytest. |
| Clinical/field evaluation | Not performed. Requires qualified professional review and informed, consented usability work. |

## 3. Existing automated suite

Run:

```powershell
python -m pytest
```

The [GitHub Actions test workflow](../../.github/workflows/tests.yml) runs the suite on pushes, pull requests, and manual dispatch using Python 3.12. It also checks Python and inline JavaScript syntax, dependency consistency, and translation JSON. A dedicated automated browser suite is not configured.

## 4. Core test cases

| ID | Scenario | Expected result |
|---|---|---|
| T-01 | Age below 13 | Return child/trusted-adult flow; do not present PHQ/GDS. |
| T-02 | Age outside 5–120 or non-numeric | Reject with client-visible validation error. |
| T-03 | Valid teen/adult age | Return nine PHQ items and four answer choices. |
| T-04 | Valid older-adult age | Return 15 GDS items and binary choices; score keyed items correctly. |
| T-05 | PHQ score at each configured cutoff | Return expected base level and chart settings. |
| T-06 | GDS score below and at positive-screen cutoff | Return configured level; do not imply unvalidated severity bands. |
| T-07 | Three or more contextual factors for mild/moderate level | Raise by at most one; never lower a score-based level. |
| T-08 | Reliable worsening on same instrument | Raise only when configured thresholds and eligible base level are met. |
| T-09 | Prior check-in uses a different instrument | Do not compare/mix PHQ and GDS trends. |
| T-10 | PHQ item 9, safety answer, or detected note phrase indicates concern | Set crisis response as configured and include localized help text. |
| T-11 | Optional note submitted | Scanner returns tier; note is absent from SQLite and application logs. Verify deployed infrastructure logging separately. |
| T-12 | Negated/benign phrase or indirect crisis wording | Record known false-positive/false-negative behavior; do not claim perfect detection. |
| T-13 | Delete saved results | Delete results and outstanding voice capabilities for the supplied UID; unrelated UID and reminder rows remain. |
| T-14 | Valid, invalid, duplicate, due, and unsubscribed reminders | Validate storage, email content, one-time send, failure retry, and unsubscribe. |
| T-15 | English/Telugu content change | Keys/placeholders match; Telugu text and required contact content are reviewed. |
| T-16 | Invalid/malformed API payload | Error is returned; no result is saved. Verify error JSON consistency. |
| T-17 | Browser keyboard/mobile use | All actions are reachable, labels/focus are clear, and crisis text is accessible. |
| T-18 | Voice capability eligibility, expiry, replay, and deletion | Only eligible adults receive a token; token is single-use, short-lived, and removed on deletion. |
| T-19 | Voice consent and user-started turns | No voice context is consumed without explicit consent; audio is accepted only during the speaking turn and stop closes the session. |
| T-20 | Voice provider and safety behavior | Gemini receives minimal result context; detected or uncertain risk bypasses ordinary AI; audio/transcript are not persisted by MindMitra and temporary provider uploads are deleted. |
| T-21 | Voice session duration and provider timeout | Per-turn audio, turn count, provider request time, and total session duration are bounded; timeout ends the session cleanly. |

Existing test modules include `test_core.py`, `test_risk.py`, `test_trend.py`, `test_safety.py`, `test_api.py`, `test_privacy_progress.py`, `test_reminders.py`, `test_i18n.py`, `test_plain_language.py`, `test_visuals.py`, and `test_voice_chat.py`.

## 5. Release gates

- All automated tests pass on the supported Python environment.
- No new unreviewed scoring, safety, or questionnaire wording is released.
- English and Telugu changes are reviewed together.
- Crisis content and contact information have a named reviewer and review date.
- Browser tests cover current critical user journeys and deletion/reminder flows.
- Voice remains disabled until qualified safety, Telugu-language, privacy/security, deployment, and provider reviews are documented.
- Browser testing verifies consent, microphone permission, start/stop, disconnect, audio playback, and HTTPS/WSS in supported browsers; mocked tests do not establish live Gemini behavior or clinical safety.
- Security/privacy and deployment checks in the [risk plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md) are complete for the target environment.
- No release claims diagnosis, clinical risk prediction, or validated effectiveness.

## 6. Browser voice prototype

The former Exotel outbound-call flow and Twilio/Gemini phone demo have been removed. The current optional browser voice session is disabled by default and uses Google Gemini. Focused mocked tests cover eligibility, one-use capabilities, deletion, consent, minimum model context, provider upload cleanup, no transcript persistence, phrase/model safety stops, errors, translations, and removed phone routes.

These tests do not validate microphone behavior across browsers, live WebSocket deployment, Gemini account configuration, speech quality, Telugu language quality, provider retention, billing, under-18 terms, or clinical safety. Before any participant-facing release, test opt-in/decline, microphone permission denial, explicit speaking start/stop, session termination, disconnected sockets, audio playback, error states, and database deletion. Test English/Telugu, accents, code-switching, speech recognition errors, and stop behavior with qualified reviewers and synthetic content. Critical failures—including diagnosis, invented resources, exposing unnecessary screening details, claimed emergency dispatch, or ignoring a stop request—block launch. Never test with people in crisis.

`tests/test_gemini_live.py` is an opt-in live-provider test for synthetic chat, English/Telugu TTS, and transcription of generated synthetic speech. It is skipped unless `MINDMITRA_RUN_LIVE_GEMINI_TESTS=1` is explicitly set and the server-side feature/paid-tier/terms/adult-only gates and API key are configured. Run it only after the provider confirms the exact intended use is permitted, in an isolated environment; it makes billable external requests. The separate generic text connectivity script has returned HTTP 503 `UNAVAILABLE` (temporary high demand) and HTTP 504 `DEADLINE_EXCEEDED`; it has not received generated text, so account access and quota remain unverified. It now uses a shared client with three bounded attempts and prints only sanitized provider diagnostics. The live audio/provider test remains unrun pending provider/legal clearance.
