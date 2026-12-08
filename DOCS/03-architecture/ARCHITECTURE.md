# MindMitra Architecture

**Status:** Flask screening app with disabled-by-default browser voice prototype | **Last updated:** 2026-12-08 | **Owner:** TBD

## 1. System context

```text
Browser
  ├─ HTML/CSS/JavaScript single-page UI
  ├─ localStorage: anonymous browser ID and language
  ├─ AudioWorklet: captures user-started turns as 16 kHz mono PCM
  └─ same-origin HTTP/JSON and WebSocket
       ↓
Python / Flask application
  ├─ age track, scoring, risk and trend rules
  ├─ English/Telugu JSON content
  ├─ rule-based safety text scanner
  ├─ reminder service
  ├─ optional WebSocket voice-session service
  └─ SQLite database
       ├─ results
       ├─ reminders (separate table; no result UID)
       └─ short-lived voice capabilities (minimal score context)
                    ↓
             Gemini Transcribe (STT)
             Gemini Flash (brief response)
             Gemini Flash-Lite TTS

Scheduled operator task → send_reminders.py → console outbox or SMTP
Legacy retention task → purge_followups.py → expires old phone-flow records only
```

The current app is a browser-based Flask application. The repository does not contain the Android source referenced by earlier versions of the voice-agent blueprint. The voice feature does not place or simulate telephone calls.

## 2. Components

| Component | Current responsibility |
|---|---|
| `app.py` | Flask routes, age mapping, instrument scoring, risk/trend rules, result text, SQLite results access, and same-origin `/api/voice-session` WebSocket. |
| `static/index.html` | Single-page user interface, browser state, forms, charts, progress, scripted support/read-aloud UI, and consented voice-session controls. |
| `static/voice-pcm.js` | Captures microphone audio after user action and down-samples it to 16 kHz mono PCM. |
| `data/en.json`, `data/te.json` | Localized UI, context options, questionnaires, tips, crisis text, reminders, and voice-session disclosures/status. |
| `modules/safety.py` | Rule-based scan for configured English, Telugu, and Tinglish patterns; returns risk tier/hits, not original text. |
| `modules/voice_chat.py` | Voice feature gates, short-lived one-use result capabilities, Gemini service orchestration, and phrase/model safety stops. |
| `modules/gemini_services.py` | Gemini transcription upload/deletion, minimal-context replies, conservative safety classification, and speech synthesis. |
| `modules/reminders.py` | Reminder persistence, email composition, console and SMTP senders. |
| `modules/followup_retention.py`, `purge_followups.py` | Expiry cleanup for legacy phone-flow records; no call or OTP behavior. |
| `send_reminders.py` | One-shot command intended to run on a schedule to send due reminders. |
| `tests/` | pytest coverage for scoring, API, safety, trend, privacy, localization, visuals, reminders, and voice-session behavior. |

## 3. Important data flows

1. The browser requests language content and question tracks from Flask.
2. The browser submits answers, context, optional note, language, and anonymous ID to `/api/assess`.
3. Flask scans the note, calculates score/risk/trend, writes results and context to SQLite, then returns result text and history. The note itself is not written to the results table.
4. For an eligible adult non-crisis result, Flask may issue a short-lived voice capability when the voice feature is enabled. The browser cannot start a session until the user accepts the disclosure and presses the voice-start control.
5. The browser opens same-origin `/api/voice-session`, sends the capability and consent, then transmits audio only during explicitly started speaking turns. Flask consumes the one-use capability and sends audio to Gemini Transcribe; it then sends minimal result context plus recognized speech to Gemini Flash and may send the response to Gemini TTS. No audio, transcript, or reply is persisted by MindMitra.
6. History and delete requests use the same client-provided anonymous ID. This is not account authentication.
7. Reminder email is stored separately and sent by the scheduled script; reminder data is not linked to the result UID.

## 4. Trust boundaries and limitations

- The browser and client-supplied UID are untrusted; there is no login or server-side user identity.
- The voice capability is a short-lived bearer token. It is hashed in the database, single-use, and scoped to minimal score context; it is not user authentication.
- SQLite is the only persistence layer in the current baseline. No migrations, encryption-at-rest configuration, or production backup service are defined here.
- The local Flask development server is not a production host; the entry point runs with debug disabled.
- Safety scanning is phrase-based; it can miss indirect language and flag benign/negated text. It is not a clinical risk assessment or validated crisis detector.
- The app uses user-provided notes only for the current request; infrastructure logging and deployment behavior must be reviewed separately.
- Google receives live speech and the minimal score summary after explicit consent. Audio is packaged in memory before upload; temporary provider uploads are deleted after transcription and interactions request `store=false`. Limited provider-side safety/security processing may still occur under Google's terms.
- The Gemini API terms restrict consumer use and clinical/medical advice, and prohibit applications likely accessed by people under 18. This is a consumer mental-health app with teen screening; adult-only hosting addresses only the age restriction. Keep Gemini voice disabled unless Google confirms the exact use is permitted or a different provider is selected.
- Deployed microphone use requires HTTPS, and WebSocket access requires WSS. Review consent, accessibility, data-processing terms, Telugu quality, and safety handling before any participant-facing release.

## 5. Browser voice session boundary

The optional voice session is disabled by default and is available only for adults aged 18 or older with an eligible level-2, non-crisis result. The user starts a session from the score card and explicitly consents. It is turn-based: the browser sends 16 kHz mono PCM to the same-origin WebSocket while the user is speaking, then submits an end-of-turn message. Gemini 3.5 Transcribe recognizes the turn, Gemini 3.8 Flash generates a short reply, and Gemini 3.8 Flash-Lite TTS synthesizes it for playback. A phrase scan runs first, followed by a conservative Gemini safety classification before ordinary reply generation. The user may stop the session at any time.

```text
Assessment → eligible result capability → user consent + start
          → browser PCM turn → Gemini transcription
          → phrase scan + Gemini safety check → Gemini response → Gemini audio → playback
```

Gemini receives the questionnaire name, score, level, language, and current/recent transcript turns; it does not receive full answers, note, context, UID, or saved history. MindMitra does not persist audio, transcript, or generated replies. A phrase match or concerning/uncertain model classification bypasses ordinary AI conversation and returns fixed localized safety guidance. Neither check is reliable crisis detection; the system does not contact a human or emergency service.

The feature remains a private prototype and must remain off until safety, Telugu-language, privacy/security, deployment, provider, and under-18 terms reviews are complete. Mocked tests do not establish live Gemini account readiness, provider terms/retention, recognition quality, or safe clinical performance.

## 6. Architecture decisions and open items

- Current baseline is Flask + browser JavaScript + SQLite.
- English and Telugu content is kept outside Python in JSON files.
- The browser voice prototype uses Google Gemini. It replaces both prior phone paths; no Exotel, Twilio, SMS OTP, or phone callback route remains.
- `MINDMITRA_PUBLIC_DEMO` remains a general preview/reminder setting. Browser voice has its own disabled-by-default feature flag.
- Linux Azure App Service is the selected host candidate. It requires WebSockets, persistent single-instance SQLite storage, HTTPS, and a threaded Gunicorn startup; resource configuration has not been verified from this workspace.
- The legacy retention utility is temporary and exists only to expire previously stored phone-flow records; it does not create or dispatch requests.
- See [Project Plan and Decision Log](../05-project-management/PROJECT_PLAN_DECISION_LOG.md) for status and owners.

## 7. Current deployment and trust-boundary diagram

```mermaid
flowchart LR
    U[User browser]
    UI[English / Telugu SPA]
    API[Flask API]
    DB[(SQLite)]
    AGE[Trusted age verifier<br/>not installed]
    AUTH[Authentication / session ownership<br/>not implemented]
    VOICE[Voice eligibility + consent + one-use capability]
    WS[Same-origin WSS endpoint]
    STT[Gemini transcription]
    LLM[Gemini classifier and reply]
    TTS[Gemini speech synthesis]
    OP[Operator secret manager / deployment controls]

    U --> UI
    UI -->|HTTPS JSON| API
    API --> DB
    API -. verifier required .-> AGE
    API -. identity required .-> AUTH
    API --> VOICE
    U -->|mic only after consent| WS
    WS --> VOICE
    VOICE -->|only after all gates| STT
    STT --> LLM
    LLM --> TTS
    OP -. server-side key/config .-> STT
    OP -. server-side key/config .-> LLM
    OP -. server-side key/config .-> TTS
```

Dashed age-verifier/authentication and provider-control nodes are missing or external dependencies, not existing implementations. Production voice must remain off until these are resolved and reviewed.
