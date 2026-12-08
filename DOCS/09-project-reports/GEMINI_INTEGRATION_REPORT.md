# Gemini Integration Report

**Status:** Implemented in code; live provider integration **FAILED (latest HTTP 503)**  
**Report date:** 2026-12-08

## SDK and implementation

- Python package requirement: `google-genai>=2.25.0,<4.0.0`.
- Installed version observed during the prior validation: `google-genai 3.7.0`.
- The shared client uses API version `v1beta`, a 30-second per-request timeout, and three total attempts (two retries) with exponential backoff, a 2-second delay cap, and jitter.
- Implemented operations use the SDK client surfaces `files.upload`, `files.delete`, `interactions.create`, and `models.generate_content`.
- Configuration rejects a missing key, missing approval settings, disabled voice, public-demo mode, or invalid model/voice identifiers.
- Reply failures are logged with only a validated HTTP/status category; provider response bodies and conversation content are not logged.
- The smoke test and voice service use the same client builder and timeout/retry settings.
- The Gemini 3.8 reply request no longer sends a custom temperature; Google's current troubleshooting documentation says Gemini 3.6+ ignores that parameter and may reject it in a future API revision.

## Configured model identifiers

| Capability | Configured default | Implemented request | Live/account check |
|---|---|---|---|
| Conversation reply and safety classification | `gemini-3.8-flash` | `models.generate_content` for replies; Interactions API for classification | Not verified |
| Speech transcription | `gemini-3.5-transcribe` | In-memory WAV upload followed by an Interactions request; upload deletion is attempted in `finally` | Not verified |
| Speech generation | `gemini-3.8-flash-lite-tts` | Interactions request with audio response format and configured voice | Not verified |
| English/Telugu voice | `Kore` for both by default | `GEMINI_VOICE_EN` and `GEMINI_VOICE_TE` are independently configurable | Language quality not verified |

The configured chat model, `gemini-3.8-flash`, is listed as a stable text-generation model in Google's current model catalog. That confirms the public model identifier, not access from this specific Google project. The STT/TTS names and voices have not been verified by live requests for this account.

## Data handling in code

- Audio is bounded and packaged as an in-memory WAV before upload.
- The provider file is deleted after transcription when a file reference is returned; cleanup failure stops the turn and is logged without transcript content.
- Classifier and TTS Interactions request `store=false`.
- Reply generation uses `models.generate_content`, not an Interactions request with `store=false`. Do not describe every provider call as explicitly configured `store=false`; confirm current provider retention behavior and reflect it accurately in consent materials.
- Reply context is minimized to questionnaire name, score, level, language, and recent conversation turns. The app does not intentionally send full answers, optional note, context factors, UID, or saved history to the reply model.
- Provider-side safety/security processing or retention may still apply.

## Actual verification

The local `.env` exists, contains a `GEMINI_API_KEY`, and is Git-ignored; the secret was not printed. The effective configured chat model is `gemini-3.8-flash`. The installed Python environment is Python 3.12.10 with `google-genai` 3.7.0. The backend loads `.env` at startup, and the standalone smoke test loads it directly when no process environment value overrides it.

Real, harmless requests were made using the configured model. Responses have alternated between HTTP 503 `UNAVAILABLE` (provider message: “This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.”) and HTTP 504 `DEADLINE_EXCEEDED` (“Deadline expired before operation could complete”). The newest result, pasted by the user after running `python scripts\gemini_smoke_test.py` at 2026-12-08 19:00 IST, again returned HTTP 503 `UNAVAILABLE` with the exact high-demand message above and no generated response. This documentation update did not make another API request. One earlier, one-off diagnostic request to `gemini-3.5-flash-lite` also returned 503; the configured model was not changed.

The 503/504 responses confirm that the request reached a provider endpoint, but they do not prove successful authentication, account entitlement, or quota status. No HTTP 429 quota response was observed. Google's API troubleshooting documentation says the SDK retries transient errors; this client now explicitly limits that behavior to three total attempts with short backoff rather than using the SDK's longer defaults. A public status-page check showed no broad severe incident at the time checked, which does not rule out model- or project-specific capacity problems.

**Next action:** Wait before another request. In Google AI Studio, verify the key is active and restricted to the Generative Language API, the project/API is enabled, the configured model is available to that project, and the project's usage/quota/billing state. The key was disclosed in chat and should be rotated before further use; replace it locally without sharing it. Do not retry repeatedly.

No latency, quota behavior, STT transcript, English/Telugu audio quality, or TTS response was observed. The opt-in test in `tests/test_gemini_live.py` was skipped in the latest full test run.

## Blockers

1. Establish in writing that the exact consumer mental-health use is allowed by Google, or choose an appropriate provider.
2. Verify paid-tier account configuration, data handling, retention, and supported model IDs.
3. Implement trusted age assurance and authenticated session ownership.
4. Obtain qualified safety, privacy, accessibility, and Telugu-language review.
5. Run the synthetic live test in an isolated approved environment, recording real observations rather than inferred success.

References: [Gemini API terms](https://ai.google.dev/gemini-api/terms), [model catalog](https://ai.google.dev/gemini-api/docs/models), [API troubleshooting and retries](https://ai.google.dev/gemini-api/docs/troubleshooting), [Google Cloud service health](https://status.cloud.google.com/), [audio](https://ai.google.dev/gemini-api/docs/audio), [speech generation](https://ai.google.dev/gemini-api/docs/speech-generation), and [Interactions API](https://ai.google.dev/gemini-api/docs/interactions).
