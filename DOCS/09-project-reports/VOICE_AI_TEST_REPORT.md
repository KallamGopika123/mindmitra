# Voice AI Test Report

**Status:** Mocked/local checks pass; live provider and deployed voice checks are **NOT RUN / BLOCKED**  
**Report date:** 2026-12-08

## Automated suite

Latest full command:

```powershell
python -m pytest -q
```

Result: **232 passed, 1 skipped, 0 failed**, with one upstream AnyIO/pytest deprecation warning. The skipped test is the opt-in live Gemini test. The suite does not publish aggregate counts by test category, so category-specific pass counts are not claimed.

| Test classification | Evidence | Result |
|---|---|---|
| MOCKED | Provider/service and voice-session tests in `tests/test_voice_chat.py`; safety, scoring, API, reminder, localization, and privacy tests | Included in the passing suite |
| LOCAL INTEGRATION | Flask test-client routes with temporary databases, including consent, eligibility, history/deletion, and health/readiness | Included in the passing suite |
| SECURITY | Tests for fail-closed defaults, origin checks, consent, capability expiry/replay, size limits, and crisis/override handling | Included in the passing suite; not a penetration test |
| END-TO-END | Prior local synthetic browser smoke covered assessment/result, language rendering, history/deletion, and voice-disabled behavior | Manual smoke only; not a maintained automated browser suite |
| LIVE PROVIDER | `scripts/gemini_smoke_test.py` | Real configured-model requests returned HTTP 503 `UNAVAILABLE` (temporary high demand) and HTTP 504 `DEADLINE_EXCEEDED`; the user's latest run at 2026-12-08 19:00 IST reproduced the 503; no generated text received. `tests/test_gemini_live.py` remains skipped; no live audio call was made. |
| DEPLOYED VOICE | HTTPS/WSS, microphone permissions, real provider audio, ingress limits | Not tested; no private deployment available |

## Capability matrix

| Capability | Implementation present | Verified live |
|---|---:|---:|
| English speech recognition | Yes | No |
| Telugu speech recognition | Yes | No |
| English speech generation | Yes | No |
| Telugu speech generation | Yes | No |
| Text conversation reply | Yes | No |
| Consent and session termination | Mocked/local tests | No deployed session |
| Crisis handling | Phrase/model gates and fixed guidance in code | Not validated as a reliable crisis detector |

## Current demonstration

The local preview at `http://127.0.0.1:5083/` is loopback-only, uses public-demo mode and an isolated temporary database, and explicitly reports `voice_enabled=false`. It does not load the `.env` key or contact Gemini. Use fictional answers only. A preview with voice disabled cannot demonstrate real AI output.

The smoke test loads credentials from `.env` server-side and prints only the model and generated response on success. On failure it prints the HTTP/status category and a sanitized, length-limited provider message; it never prints the API key. Both the smoke test and backend share a client configured for a 30-second per-attempt timeout and three total attempts with bounded exponential backoff.

## Live-test gate

Run the opt-in provider test only after provider-use clearance, paid-tier confirmation, age-assurance/authentication design, qualified safety/privacy/language review, and a private isolated environment are established. The test creates a synthetic chat request, English and Telugu TTS audio, then transcribes generated synthetic audio. Record actual latency, response validity, model identifiers, audio format, and errors. Do not treat skipped tests or mocks as provider success.
