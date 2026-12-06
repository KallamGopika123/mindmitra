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
| Voice audio/transcript | Not collected by current app; proposed future call may process audio through external providers | Provider processing, retention, training use, region, and deletion are undecided. Review and disclose before any call pilot; no recording or transcript retention is the proposed default. |
| Call phone number and consent | Not collected by current app; proposed future opt-in calling only | Would be sensitive contact/consent data. Store separately from screening results, restrict access, prevent abusive calls, and define deletion before implementation. |
| Minimal screening context for a call | Not sent to an LLM by current app; a limited summary/safety context is proposed | Must be minimized, consented, and separated from direct identifiers. Never send the full answer set or optional note by default. |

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
| R-08 | Future voice provider stores/processes audio or transcript contrary to user expectations | No integration; provider not finalized | Keep integration on hold until provider terms, region, retention, training use, consent, deletion, and failure behavior are reviewed. Proposed default: no recording or transcript retention, subject to provider verification. |
| R-09 | A future AI agent misses a crisis, gives harmful advice, or is mistaken for a clinician | Agent not integrated | Keep safety transitions and call eligibility deterministic; constrain the LLM to supportive language; do not use it as the risk assessor or emergency service; require qualified review and rollback. |
| R-10 | Debug mode or development server is exposed to the internet | `app.py` enables debug mode for local run | Use a production WSGI server with debug disabled, HTTPS, protected configuration, and deployment review. |
| R-11 | An attacker or accidental duplicate request causes unwanted or abusive outbound calls | No call API exists; current UID is client-controlled | Require explicit consent, number verification or equivalent abuse controls, rate limits, idempotency, cancellation, and authenticated provider callbacks before public use. |
| R-12 | A call reaches the wrong person or reveals screening information in voicemail | No call flow exists | Disclose AI identity first, verify the intended recipient and privacy before discussing sensitive information, never include screening details in caller ID/messages/voicemail, and define retry behavior. |
| R-13 | Speech recognition errors or language mismatch hide a safety signal | No speech processing exists | Evaluate English, Telugu, code-switching, accents, and ASR uncertainty. A missing phrase match must not be treated as proof of safety; keep help controls and conservative reviewed fallback behavior. |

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

## 5. Proposed outbound calling privacy and safety gate

The current app has no calling feature. The proposed direction is an outbound call that the user explicitly requests after screening. The backend—not the LLM—must create and place the call after consent and eligibility checks. The LLM is a bounded conversational layer and cannot place calls, decide clinical risk, browse, infer location, or contact emergency services.

Before any integration or pilot:

- Document the full flow across the app, call worker, telephony provider, speech provider, and LLM provider. Include subprocessors, processing regions, data transfers, provider logs, and incident contacts.
- Define the consent wording and version, call purpose, eligibility policy, age scope, contact-number handling, verification/abuse controls, cancellation, and retry behavior.
- Explain that voice audio is processed by providers even if MindMitra does not record or retain it. Verify no-training terms and actual provider retention/deletion behavior before making claims.
- Proposed default: do not record calls or retain transcripts. Keep only minimal call status and consent evidence for a defined purpose and retention period. The exact period is open.
- Keep phone numbers and call-job data separate from screening results. Send the LLM only a minimum, consented summary and necessary safety context; never send the optional note or full answer set by default.
- Do not log phone numbers, screening answers, raw audio, transcripts, or prompts in routine application, proxy, analytics, crash, or provider logs.
- Treat the current browser UID as untrusted; establish scoped authorization and anti-abuse controls before exposing an outbound-call endpoint.
- Approve a deterministic eligibility and emergency policy. Urgent safety signals must show app-owned help immediately and must not automatically trigger a general-purpose AI call.
- Offer human escalation only if a real, trained service is staffed and its availability and limits are clearly disclosed. Do not imply monitoring or emergency dispatch.
- Complete qualified mental-health, Telugu-language, privacy, security, and local telecom/legal review before a controlled pilot.

The detailed proposed call sequence and open decisions are in [MINDMITRA_AGENT_BLUEPRINT.md](../03-architecture/MINDMITRA_AGENT_BLUEPRINT.md). This gate does not mean the feature is approved or implemented.

## 6. Incident response outline

1. The on-call/project owner (TBD) records the report, time, affected service, and immediate safety impact without copying unnecessary personal content.
2. Contain the issue: disable the affected feature/service, restrict access, or stop reminder sending as appropriate.
3. Preserve only necessary operational evidence; do not circulate raw notes, answers, transcripts, or credentials.
4. Rotate exposed secrets and restore from a verified clean backup when applicable.
5. Assess affected data and notify appropriate stakeholders/users/regulators as required by the actual deployment and applicable law.
6. Record root cause, remediation, owner, and follow-up test; update this plan and release notes.

## 7. Review cadence

Review before every public release, after a material data-flow/provider change, after an incident, and at least annually if the project remains active. Owner and review date must be assigned before production launch.
