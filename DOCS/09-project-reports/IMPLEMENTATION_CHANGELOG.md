# MindMitra Implementation Changelog

This file records the current implementation work and verification status. Changes are in the working tree; no commit is implied.

## 2026-12-08 - Safety, provider readiness, and demonstration

### Application and privacy controls

- Added fail-closed voice eligibility when no trusted server-side age verifier is installed.
- Added origin allowlisting for browser voice consent and WebSocket requests.
- Added timestamped/versioned consent receipts and require consent before capability consumption.
- Bounded HTTP request size, added liveness/readiness routes, and retained short-lived one-use voice capabilities.
- Changed temporary WAV construction to in-memory buffering and attempt provider-file deletion after transcription.
- Kept provider credentials out of browser code and Git-tracked environment templates.

### Voice and interface

- Added the optional English/Telugu browser voice flow with microphone permission handling, explicit turn controls, transcript/reply rendering, audio playback, text fallback, and session cleanup.
- Added Gemini service paths for transcription, reply generation, safety classification, and speech synthesis.
- Added a fail-closed classifier-override heuristic, including a regression case for the latest audit example. This heuristic does not make model crisis screening reliable.
- Added clear English/Telugu public-demo wording that voice conversation is disabled in this preview.

### Tests, CI, and documentation

- Added mocked provider, voice-session, eligibility, consent, token, origin, and privacy tests, plus an opt-in live synthetic-provider test.
- Added Python 3.12 Windows/Ubuntu CI checks for dependency consistency, Python compilation, translation JSON, inline JavaScript syntax, and pytest.
- Updated architecture, product, risk, deployment, and testing documentation; added the requested audit, provider, test, security, Azure, environment, and readiness reports.
- Added `scripts/gemini_smoke_test.py`, which loads the local ignored `.env`, makes one generic text request, never prints the key, and returns a failure status on provider/network errors. Added tests for missing-key and no-key-output behavior.

### Verification

- Latest full suite: **232 passed, 1 skipped, 1 upstream deprecation warning**.
- Added one shared Gemini client builder for the backend and smoke script, with a 30-second per-attempt timeout and three total attempts with bounded exponential backoff and jitter.
- Removed the custom temperature from Gemini 3.8 reply generation and added safe HTTP/status-only provider logging.
- The standalone smoke script reports sanitized provider diagnostics without printing credentials. Live requests returned HTTP 503 `UNAVAILABLE` with Google's temporary high-demand message and HTTP 504 `DEADLINE_EXCEEDED`; the user's latest run at 2026-12-08 19:00 IST reproduced the 503. No generated response was received.
- `git diff --check` passed after the latest changes.
- Local preview responded on loopback with public-demo mode enabled and voice disabled.
- No successful Gemini call, real-audio provider test, Azure deployment, or real-user test was performed. Phase 2 remains blocked on a successful Phase 1 request.

## Outstanding

- Live provider and model compatibility checks remain blocked pending provider/intended-use approval and controlled test configuration.
- Genuine adult age assurance, authenticated identity/session binding, deployment ingress controls, and privacy/legal reviews remain external or unimplemented requirements.
