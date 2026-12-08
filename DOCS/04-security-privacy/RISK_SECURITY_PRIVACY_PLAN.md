# MindMitra Risk, Security and Privacy Plan

**Status:** Draft; not a security audit or compliance certification | **Last updated:** 2026-12-06 | **Risk owner:** TBD

## 1. Scope and principles

This plan describes risks visible from the current source and identifies controls required before any public deployment. It does not establish that MindMitra complies with a law or security standard. The product handles sensitive wellbeing answers and should use data minimization, clear consent, least privilege, short retention, and honest limitations.

## 2. Data inventory

| Data | Current path/storage | Sensitivity and control |
|---|---|---|
| Age, questionnaire answers, context, score, level, timestamp | Sent to `/api/assess`; result and context stored in SQLite under browser-generated UID | Sensitive wellbeing data. No authentication or server-side identity exists. Limit access and define retention before deployment. |
| Optional note | Sent to `/api/check_text` and `/api/assess`; scanned in request handling; not inserted into results table by app code | Highly sensitive free text. Do not log request bodies; verify hosting/proxy/APM settings. |
| Anonymous UID and language | Browser local storage; UID used in API payloads | Pseudonymous, client-controlled identifier; not proof of identity or authorization. |
| Reminder email, language, due time, unsubscribe token | Separate `reminders` SQLite table | Personal contact data. No result UID is stored in this table. Restrict access and delete sent/unsubscribed records. |
| SMTP credentials | Environment variables at runtime | Secret. Never commit, print, or expose to client. Rotate if exposed. |
| Browser voice audio/transcript | After explicit consent, audio is uploaded to Google Gemini for transcription; recognized text, recent in-session turns, and minimal score context are sent to Gemini for replies; generated text may be sent for synthesis | MindMitra does not persist audio, transcripts, or replies. It deletes temporary uploads after transcription and Interactions use `store=false`; if deletion fails, the provider Files API may retain files for up to 48 hours. Provider-side security processing/retention still applies. Use paid-tier processing for real-user content and verify current terms. |
| Voice capability and score summary | Short-lived capability stored hashed with minimal result context in SQLite; one-use and ten-minute expiry | Bearer capability, not identity authentication. Expired tokens are invalid immediately and stale rows are purged on subsequent database use; protect database access. |
| Legacy phone-flow data | Possible existing contact/status rows in `followup_eligibility` and `followup_jobs` tables | No new phone requests are created. Retain the temporary purge job until the approved retention window ends; do not delete screening data. |

## 3. Risk register

| ID | Risk | Current status | Required treatment |
|---|---|---|---|
| R-01 | User or operator mistakes screening output for diagnosis or treatment advice | Product limitation | Keep plain-language screening disclaimer and human-care guidance on relevant screens; professional review before release. |
| R-02 | Safety phrase scan misses indirect/ambiguous risk or flags harmless/negated text | Known limitation | Do not market as crisis detection; maintain visible human/emergency help; test false positives/negatives; qualified review. |
| R-03 | Sensitive results are accessed or altered through a guessable/client-controlled UID or exposed endpoint | No authentication; production access model undefined | Do not expose publicly until an access-control/privacy review chooses an appropriate design; add rate limits and authorization controls where needed. |
| R-04 | Optional note is captured by infrastructure logs even though application code does not persist it | Infrastructure configuration unknown | Disable body logging for sensitive routes; review reverse proxy, error reporting, tracing, and backups. Test the deployed configuration. |
| R-05 | SQLite file is lost, copied, or read by an unauthorized operator | Local file storage; no backup policy defined | Restrict filesystem permissions, define encrypted backup/retention/deletion, and rehearse restore. |
| R-06 | Reminder email or SMTP credential is exposed | Email is stored separately; deployment controls unknown | Protect DB and environment secrets; use TLS; restrict SMTP account; rotate credentials; never include screening content in email. |
| R-07 | Telugu text, modified wording, cutoffs, or age policy is misunderstood | Not clinically/language validated | Review with qualified counselor/psychologist and fluent Telugu reviewer; record approval and review date. |
| R-08 | Google processes browser voice audio/transcripts contrary to user expectations | Browser voice is disabled by default; Gemini terms and account handling are not approved | Disclose audio, minimal result context, and conversation-turn sharing before consent; require paid tier, review current terms and provider retention, and test privately with synthetic content. |
| R-09 | AI output or phrase scanning misses a crisis or is mistaken for care | Browser voice uses a phrase-based scan; it is not a validated safety system | Keep the feature off pending qualified review; preserve visible human/emergency resources; do not describe the scan as crisis detection or clinical care. |
| R-10 | Development server is exposed as a production service | The local Flask server is not a production WSGI host, even with debug disabled | Use a production WSGI server with debug disabled, HTTPS, protected configuration, and deployment review. |
| R-11 | Browser microphone captures audio unexpectedly or remains active after the user stops | Capture is controlled by an explicit speaking button and session controls; browser/device behavior varies | Verify start/stop, permission denial, tab close, disconnect, and cleanup in supported browsers; show clear recording/listening status. |
| R-12 | A stolen or replayed capability starts an unauthorized voice session | Capability is short-lived, hashed, and intended for one use | Enforce one-use consumption, origin checks, expiry, and minimal scope; test concurrent replay and deletion behavior. |
| R-13 | Telugu speech recognition or synthesis is inaccurate | Gemini speech quality is not validated for target users | Obtain fluent Telugu review; test accents/code-switching with synthetic content before any participant-facing release. |
| R-14 | Gemini voice is used in a product likely accessed by minors, contrary to provider terms | The shared MindMitra app includes teen screening flows and has no age-assurance integration | Keep the Gemini feature off in the shared deployment. Require genuine age assurance and adult-only access controls; the server approval flag or self-reported age alone is not proof. |
| R-15 | Intended use conflicts with Gemini terms restricting consumer use or clinical/medical advice | MindMitra is a consumer mental-health screening app; an AI conversation about results may be viewed as medical advice despite disclaimers | Keep the feature off until Google/provider and qualified legal reviewers approve the exact use case in writing, or choose a provider whose terms permit it. |

## 4. Baseline controls and required controls

### Present in application code (verify before release)

- The optional note is not inserted into the results table by application code.
- Reminder emails and result records use separate tables; reminders have no result UID.
- Reminder sending defaults to a local console/outbox mode.
- Unsubscribe removes the matching reminder token.
- User-facing text warns that screening is not diagnosis and provides crisis contacts.

### Required before production use

- Document the data controller/operator, purpose, legal basis/consent process, retention period, deletion workflow, and user contact for privacy concerns.
- Decide access control and deployment isolation; a random browser UID alone is not authentication.
- Protect the database and backups; configure least-privilege filesystem and operator access.
- Confirm HTTPS, secure headers, rate limiting, request-size limits, dependency update process, and production error handling.
- Ensure app, proxy, analytics, tracing, and crash logs never store notes, answers, tokens, or secrets unnecessarily.
- Review email consent, sender/domain configuration, unsubscribe reliability, and PII retention.
- Complete qualified clinical, Telugu-language, accessibility, and privacy/security reviews.
- Do not claim compliance with HIPAA, GDPR, or other regimes without a deployment-specific assessment.

## 5. Disabled-by-default browser voice prototype

The former Exotel outbound follow-up and Twilio/Gemini demo have been removed from the application. The optional replacement is a turn-based, user-started browser conversation using Gemini 3.5 Transcribe, Gemini 3.8 Flash, and Gemini 3.8 Flash-Lite TTS. It is not a telephone call and must remain disabled until safety, Telugu-language, privacy/security, deployment, provider, under-18, and intended-use terms reviews are completed.

The browser voice feature is restricted server-side to opted-in adults with eligible level-2, non-crisis results. The browser requests microphone access only after the user accepts the disclosure and starts the session; audio is sent only while the user presses the speaking control. Gemini receives a minimal score summary and current/recent transcript turns, not the user's full answers, note, context, UID, or saved history. MindMitra does not persist audio, transcripts, or replies. Uploaded audio is deleted after transcription and Interactions use `store=false`, but Google may perform limited provider-side safety/security processing or retention.

Before enabling:

- Keep `MINDMITRA_WEB_VOICE_ENABLED=0` and all Gemini approval gates at `0` until the required reviews and private deployment checks are complete.
- Do not enable Gemini voice in the current shared deployment likely to be accessed by minors. A separate adult-only deployment addresses only the under-18 restriction, not the consumer-use or medical-advice restrictions.
- Do not enable Gemini voice for this consumer mental-health product until provider/legal reviewers confirm in writing that its consumer/clinical intended use complies with the current terms; disclaimers do not establish this.
- Verify Gemini paid-tier account use, terms, data handling, billing, and retention; configure credentials only in the server secret manager.
- Require HTTPS/WSS in deployment; verify same-origin access, mic permission denial, explicit start/stop, session termination, and logging redaction.
- Test English/Telugu recognition, synthesis, accents, code-switching, safety messaging, and accessibility with qualified reviewers and synthetic content.
- Preserve visible safety resources. The phrase scanner is unvalidated and does not provide crisis detection, emergency dispatch, or human handoff.
- Keep the temporary legacy retention job until existing phone-flow data has passed its approved retention window. Do not remove screening history or the database as part of this migration.

The detailed boundary is in [MINDMITRA_AGENT_BLUEPRINT.md](../03-architecture/MINDMITRA_AGENT_BLUEPRINT.md).

## 6. Incident response outline

1. The on-call/project owner (TBD) records the report, time, affected service, and immediate safety impact without copying unnecessary personal content.
2. Contain the issue: disable the affected feature/service, restrict access, or stop reminder sending as appropriate.
3. Preserve only necessary operational evidence; do not circulate raw notes, answers, transcripts, or credentials.
4. Rotate exposed secrets and restore from a verified clean backup when applicable.
5. Assess affected data and notify appropriate stakeholders/users/regulators as required by the actual deployment and applicable law.
6. Record root cause, remediation, owner, and follow-up test; update this plan and release notes.

## 7. Review cadence

Review before every public release, after a material data-flow/provider change, after an incident, and at least annually if the project remains active. Owner and review date must be assigned before production launch.
