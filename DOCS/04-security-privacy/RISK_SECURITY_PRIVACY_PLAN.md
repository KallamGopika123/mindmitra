# MindMitra Risk, Security and Privacy Plan

**Status:** Draft; not a security audit or compliance certification | **Last updated:** 2026-11-28 | **Risk owner:** TBD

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
| Voice audio/transcript | Not collected by current app | Any future provider processing/retention is unknown and requires review and explicit disclosure before use. |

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
| R-08 | Future voice provider stores/processes audio or transcript contrary to user expectations | No integration; provider not finalized | Keep integration on hold until provider terms, region, retention, training use, consent, deletion, and failure behavior are reviewed. |
| R-09 | A future AI agent misses a crisis or gives incorrect advice/resources | Agent not integrated | Agent must not diagnose, dispatch, or replace app-owned controls; start without tools; evaluate crisis cases; clinical review and rollback gate. |
| R-10 | Debug mode or development server is exposed to the internet | `app.py` enables debug mode for local run | Use a production WSGI server with debug disabled, HTTPS, protected configuration, and deployment review. |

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

## 5. Voice-agent privacy gate (future, currently on hold)

Before any voice integration, document the provider, data flow, audio/transcript processing and retention, training use, location/region, consent wording, deletion options, and incident contact. Default design: do not send screening scores, answers, or notes; do not retain transcripts; no outbound calls; no location collection; no tools in the first version. Keep end/mute and emergency-help controls in the client and usable without model output.

## 6. Incident response outline

1. The on-call/project owner (TBD) records the report, time, affected service, and immediate safety impact without copying unnecessary personal content.
2. Contain the issue: disable the affected feature/service, restrict access, or stop reminder sending as appropriate.
3. Preserve only necessary operational evidence; do not circulate raw notes, answers, transcripts, or credentials.
4. Rotate exposed secrets and restore from a verified clean backup when applicable.
5. Assess affected data and notify appropriate stakeholders/users/regulators as required by the actual deployment and applicable law.
6. Record root cause, remediation, owner, and follow-up test; update this plan and release notes.

## 7. Review cadence

Review before every public release, after a material data-flow/provider change, after an incident, and at least annually if the project remains active. Owner and review date must be assigned before production launch.
