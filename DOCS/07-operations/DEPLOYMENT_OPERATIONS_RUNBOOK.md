# MindMitra Deployment and Operations Runbook

**Status:** Azure App Service selected for a private browser-voice prototype; deployment and operations still unverified | **Last updated:** 2026-12-06 | **Operations owner:** TBD

## 1. Current deployment status

Azure Linux App Service is the selected host candidate, but no app resource or Gemini provider settings have been verified from this workspace. The `app.py` entry point has debug mode disabled, but Flask's development server is still not an approved host. No live Gemini voice session has been tested.

## 2. Local setup and verification

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest
python app.py
```

Open `http://127.0.0.1:5000`. Stop with Ctrl+C. Use test databases for tests; do not use real screening information during demos.

## 3. Configuration

| Variable | Purpose | Default |
|---|---|---|
| `MINDMITRA_DB` | SQLite database path | `screening.db` beside `app.py` |
| `MINDMITRA_MAIL_MODE` | `console` writes files; `smtp` sends email | `console` |
| `MINDMITRA_OUTBOX` | Console-mode email output folder | `outbox` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | SMTP connection settings | No host; SMTP cannot start without it |
| `MAIL_FROM` | Sender header | `MindMitra <no-reply@localhost>` |
| `APP_URL` | Base URL used in reminder links | `http://127.0.0.1:5000` |
| `MINDMITRA_WEB_VOICE_ENABLED` | Enables optional browser voice when Gemini settings and approval gates are valid | `0` |
| `MINDMITRA_ALLOWED_ORIGINS` | Comma-separated exact browser origins authorized for voice, including scheme and optional port | Empty; voice origin checks fail closed |
| `MINDMITRA_GEMINI_PAID_TIER_CONFIRMED`, `MINDMITRA_GEMINI_TERMS_APPROVED` | Operator confirms paid-tier use and written approval of current terms for the intended use | `0` |
| `MINDMITRA_GEMINI_ADULT_ONLY_DEPLOYMENT` | Operator confirms an isolated adult-only deployment; not valid for the shared youth-accessible app | `0` |
| `mindmitra_age_assurance_verifier` | Trusted server integration installed in `app.extensions`; returns exactly `True` only for an independently verified adult | Not installed; voice capabilities are not issued |
| `GEMINI_API_KEY` | Server-side Gemini API credential | No key; voice unavailable |
| `GEMINI_CHAT_MODEL`, `GEMINI_STT_MODEL`, `GEMINI_TTS_MODEL` | Reply, transcription, and synthesis models | Defaults in `.env.example` |

Set secrets in the target environment's secret manager. Never commit `.env`, passwords, or real credentials.

## 4. Reminder operations

Run once daily using a scheduler:

```powershell
python send_reminders.py
```

Default console mode writes email files to the outbox. To test due reminders without waiting:

```powershell
python send_reminders.py --pretend-days 14
```

Real SMTP sending requires verified sender/domain settings, TLS-capable SMTP, correct unsubscribe URL, and an operator responsible for failures. Do not test by sending to people without consent.

## 5. Database operations

- The app creates `results`, `reminders`, and `web_voice_capabilities` tables at runtime; there is no migration command.
- Database location is controlled by `MINDMITRA_DB`.
- Before any upgrade, stop writes or use a consistent SQLite backup mechanism and verify the backup can be restored.
- Define encryption, access permissions, backup frequency, retention, deletion, and restore owner before production.
- Do not copy production DB files to laptops, tickets, or unapproved storage.
- No automatic expiry policy for results is implemented; product/privacy owner must decide one.

## 6. Azure App Service hosting checklist

- Use Linux App Service with Python 3.12 and deploy the repository root with `SCM_DO_BUILD_DURING_DEPLOYMENT=1`.
- Set the Gunicorn startup command to `gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 --threads 8 app:app`; declare Gunicorn in requirements. The thread worker mode supports Flask-Sock WebSocket routes.
- Enable WebSockets and HTTPS Only. Production microphone access requires HTTPS and the same-origin voice WebSocket uses WSS.
- Configure `MINDMITRA_ALLOWED_ORIGINS` with the exact canonical HTTPS origins for the deployed app. Voice consent and WebSocket requests are rejected if the request `Origin` is missing, malformed, or not on this list; the request `Host` is not used as the trust anchor. Plain HTTP origins are accepted only for loopback development.
- Add Gemini settings to protected App Service settings, preferably using Key Vault references for secrets. Do not copy secret values into source control, this runbook, or chat.
- Keep SQLite on persistent storage (`MINDMITRA_DB=/home/screening.db`) and run one app instance only. Migrate to a shared database before scaling out.
- Keep `MINDMITRA_WEB_VOICE_ENABLED=0` until privacy/security, safety, Telugu-language, accessibility, and provider reviews are documented.
- The application has no built-in authentication or age-assurance provider. The assessment age is self-reported. Do not set the adult-only deployment flag as a substitute: voice capability issuance fails closed unless trusted server code installs an age verifier under `app.extensions["mindmitra_age_assurance_verifier"]` that verifies the current request and returns exactly `True`. The shared app currently has no such integration.
- Voice consent is recorded with its disclosure version and timestamp on the one-use capability after the affirmative browser action. This records the flow but does not authenticate the person or cryptographically prove a human read the disclosure; add authenticated user/session binding before any real-user deployment.
- Keep the daily `python purge_followups.py` job only until legacy phone-flow rows have passed the approved retention window; this script does not create calls or new records.
- Keep Gemini disabled unless Google confirms in writing that this exact consumer mental-health use is allowed, or a provider whose terms permit it is selected. Adult-only hosting addresses only the under-18 restriction and does not resolve consumer-use or medical-advice restrictions. After clearance, verify paid-tier account configuration, genuine age assurance, authenticated session binding, WSS behavior, consent and mic controls, speech quality, provider upload deletion, logging, and cost using synthetic content in the approved environment.

## 7. General production readiness checklist

Do not deploy the development server. Before public service, select and document:

- secure headers, edge/application rate limits, and error pages. Flask request bodies are limited to 64 KiB; configure ingress/WebSocket message and connection rate limits separately;
- monitor `/healthz` for process liveness and `/readyz` for SQLite readiness. These probes do not verify Gemini connectivity, age assurance, or production approval;
- access-control strategy for UID-based history/delete APIs;
- secret management and SMTP provider;
- log redaction and monitoring that excludes notes, answers, emails, tokens, and secrets;
- database persistence, backup/restore, retention, deletion, and incident response;
- uptime/alert owner and support contact;
- reviewed emergency contact content and operational process.

## 8. Incident and rollback

On a safety, privacy, or availability incident: disable the affected feature if necessary, preserve minimal operational evidence, restrict access, notify the designated owner, and follow the [risk and privacy plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md). Rollback procedure is deployment-specific and must be tested before launch. If reminder sending is the issue, stop the scheduled `send_reminders.py` job and preserve only the minimum information required to diagnose it.
