# MindMitra Deployment and Operations Runbook

**Status:** Local-development instructions; production runbook incomplete | **Last updated:** 2026-11-28 | **Operations owner:** TBD

## 1. Current deployment status

The repository documents local Flask execution. No production host, WSGI server, HTTPS configuration, monitoring, backup schedule, or on-call process is defined. The `app.py` development entry point enables Flask debug mode; do not expose it publicly.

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

- The app creates `results` and `reminders` tables at runtime; there is no migration command.
- Database location is controlled by `MINDMITRA_DB`.
- Before any upgrade, stop writes or use a consistent SQLite backup mechanism and verify the backup can be restored.
- Define encryption, access permissions, backup frequency, retention, deletion, and restore owner before production.
- Do not copy production DB files to laptops, tickets, or unapproved storage.
- No automatic expiry policy for results is implemented; product/privacy owner must decide one.

## 6. Production readiness checklist

Do not deploy the development server. Before public service, select and document:

- production WSGI server and hosting platform;
- debug disabled, HTTPS, secure headers, request limits, rate limits, and error pages;
- access-control strategy for UID-based history/delete APIs;
- secret management and SMTP provider;
- log redaction and monitoring that excludes notes, answers, emails, tokens, and secrets;
- database persistence, backup/restore, retention, deletion, and incident response;
- uptime/alert owner and support contact;
- reviewed emergency contact content and operational process.

## 7. Incident and rollback

On a safety, privacy, or availability incident: disable the affected feature if necessary, preserve minimal operational evidence, restrict access, notify the designated owner, and follow the [risk and privacy plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md). Rollback procedure is deployment-specific and must be tested before launch. If reminder sending is the issue, stop the scheduled `send_reminders.py` job and preserve only the minimum information required to diagnose it.
