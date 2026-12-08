# MindMitra Browser Voice Blueprint

**Status:** Disabled-by-default prototype; not approved for public, clinical, or unsupervised use
**Last updated:** 2026-12-06

## 1. Product boundary

MindMitra v2 may offer an optional, user-started, in-browser voice conversation about an eligible screening result. It is an audio interaction inside the existing web app, not a real or simulated phone call. It does not dial a number, request a phone number, send an OTP, or trigger provider callbacks.

The voice guide may explain the displayed screening result, ask one gentle question at a time, and offer low-risk next steps. It is not a clinician, diagnosis, therapy, treatment, emergency service, or human handoff. Screening results and the conversation are not a substitute for qualified support.

## 2. Current implementation

- The feature is disabled unless `MINDMITRA_WEB_VOICE_ENABLED=1`, Gemini settings validate, paid-tier/terms/adult-only approval gates are enabled, an age verifier is installed, an origin allowlist is configured, and public-demo mode is off. Google's current terms restrict use to professional/business purposes, prohibit consumer use and clinical/medical advice, and prohibit services likely accessed by minors. MindMitra is a consumer mental-health screening app; adult-only hosting addresses only the under-18 restriction. Do not enable Gemini unless Google confirms in writing that this exact use is allowed, or switch to a provider whose terms permit it. An environment flag is not proof of compliance.
- The result card offers voice only to adults aged 18 or older with an eligible level-2, non-crisis result. The browser does not start the session automatically.
- The user must accept the localized disclosure and press the start button before microphone permission is requested and result context is sent.
- The conversation is turn-based. The browser streams 16 kHz, 16-bit, mono PCM only while the user activates the speaking control. A turn is capped at 30 seconds; a session is capped at eight turns and ten minutes.
- Gemini 3.5 Transcribe recognizes the turn (85+ languages and code-switching are model capabilities, not validated MindMitra quality). Gemini 3.8 Flash produces a short response. Gemini 3.8 Flash-Lite TTS synthesizes the response for playback in English or Telugu.
- The browser can end the session at any time. Audio, transcript, and generated replies are not persisted by MindMitra.

## 3. Request and data flow

```text
Assessment
  → eligible result + short-lived capability
  → localized disclosure + explicit consent + user starts session
  → same-origin WebSocket with single-use capability
  → user speaking turn sent as PCM
  → Gemini audio transcription (in-memory WAV upload; provider file deleted after processing)
  → phrase-based scan + conservative Gemini safety classification
  → Gemini response only if both safety checks allow
  → phrase-based output check + Gemini speech synthesis
  → localized text/audio reply to browser
```

The LLM receives the questionnaire name, score, non-crisis level, language, the current transcript, and recent in-session turns after consent. It does not receive full questionnaire answers, the optional note, screening context, browser UID, or saved history. Conversation turns are held in memory and only the most recent four exchanges are sent as context. The result capability is random, stored as a hash, single-use, and invalid after ten minutes. Stale rows are purged during subsequent app database operations; deleting the user's saved data also deletes unused capabilities.

Transcripts and audio exist in memory only for the active turn/session and are returned to the user's browser as text and synthesized audio. No audio, transcript, or model reply is written to a MindMitra table. The app deletes uploaded audio after transcription; if deletion fails, Google Files API retention of up to 48 hours may apply. Interactions calls specify `store=false`. Google may still perform limited provider-side safety/security processing under its terms. Free-tier content may be used to improve Google's products; use paid-tier processing for real-user content. Do not claim provider-side deletion or zero retention.

Common transcript attempts to instruct or override the safety classifier are blocked by a deterministic heuristic and receive the fixed localized safety guidance. The classifier receives trusted instructions separately from the transcript user input through the Interactions API. This guard, the phrase scanner, and the model check are not reliable crisis detection and do not provide emergency dispatch or human handoff. A provider safety-check error ends the ordinary AI session without generating a response.

## 4. WebSocket contract

Route: same-origin `WS /api/voice-session` in local development and `WSS` over HTTPS in deployment. The server checks the request origin and rejects non-local insecure origins.

1. The client sends a JSON start message with the result capability and explicit consent: `{"type":"start","token":"...","consent":true}`.
2. The server validates and consumes the capability, then sends `{"type":"ready"}`.
3. While the user presses the speaking control, the client sends binary 16 kHz mono PCM audio.
4. On `{"type":"end_turn"}`, the server transcribes the buffered audio and returns a transcript event followed by a text/audio reply event.
5. On `{"type":"end"}`, the server closes the session. A phrase match or concerning/uncertain Gemini safety classification returns localized fixed safety guidance and terminates the conversation.

The server rejects missing consent, invalid/expired/replayed capabilities, empty or oversized audio, turns beyond the configured limit, and sessions beyond ten minutes. Provider failures produce a localized error state; they are not replaced with a successful-looking answer.

## 5. Safety and privacy requirements

- Keep screening, eligibility, crisis resources, deletion, history, reminders, and English/Telugu support unchanged.
- Never send notes, full answers, contact details, UID, or saved screening history to the model.
- Do not persist audio, transcript, or generated replies, and do not log conversation content or provider secrets.
- Preserve visible localized crisis resources. A phrase match or concerning/uncertain model classification bypasses ordinary AI replies and returns fixed safety guidance.
- Block common transcript attempts to override the safety classifier before calling the classifier, and pass classifier instructions separately from transcript user data.
- The phrase scanner is heuristic, not validated; it can miss indirect language or flag benign language. It is not crisis detection, emergency dispatch, or human escalation.
- Use clear listening/speaking/stop controls, disclose provider processing, and request microphone access only after the user acts.
- Deployed use requires HTTPS/WSS, private provider configuration, access/logging review, and a tested production WebSocket-capable server.

## 6. Configuration and rollout

Server-side settings are listed in `.env.example`: `MINDMITRA_WEB_VOICE_ENABLED`, `MINDMITRA_GEMINI_PAID_TIER_CONFIRMED`, `MINDMITRA_GEMINI_TERMS_APPROVED`, `MINDMITRA_GEMINI_ADULT_ONLY_DEPLOYMENT`, and `GEMINI_API_KEY`, plus model and voice IDs. Keep all gates off until provider/legal, privacy, safety, and language reviews pass. Never expose the key in the browser or commit it.

The feature must remain disabled until all of the following are documented:

1. Qualified safety/mental-health review of disclosure, prompts, phrase handling, and crisis resources.
2. Fluent Telugu review and testing of recognition, synthesis, accents, and code-switching.
3. Privacy/security review of consent, browser audio, data flows, logs, retention, access, and deletion.
4. Google Gemini paid-tier review of terms, data processing, retention, billing, model availability, and the under-18 restriction.
5. Private HTTPS/WSS deployment checks, accessibility/browser tests, monitoring, and rollback.

Mocked tests do not establish live Gemini readiness, provider deletion behavior, speech quality, or clinical safety. Do not use real screening content or participants in crisis for provider tests; begin with synthetic content in a private, isolated adult-only environment after all reviews.

## 7. Retired phone integrations

The previous Exotel score-card outbound-call flow and the separate Twilio/Gemini fictional phone demo have been removed from the application and are not dependencies of browser voice. The temporary `purge_followups.py` utility only expires legacy phone-flow records already in SQLite; it creates no new phone requests. Keep it until the approved legacy retention period has elapsed. Do not drop or delete screening tables or history as part of this migration.
