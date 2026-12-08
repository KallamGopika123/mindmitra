# MindMitra

An age-adaptive, multilingual (English and Telugu) web app for **depression screening, risk stratification and follow-up support**. Final-year B.Tech project.

> **Important:** MindMitra is a screening and support tool. It does **not** diagnose depression, does not give medical advice, and does not replace a doctor, psychologist or counselor. Its wording, Telugu text and settings have not been clinically validated.

**If you or someone you know is in danger, call 112. In India you can also call Tele-MANAS on 14416 (or 1800-89-14416).**

## What it does

- **Age-based screening.** Under 13: asks the child to involve a trusted adult. Ages 13 to 59: PHQ-9. Age 60 and over: GDS-15.
- **Safety first.** A safety question, PHQ-9 item 9, and a rule-based safety monitor that reads an optional note in English, Telugu and Telugu typed in English letters. Any sign of self-harm shows helplines at once.
- **Risk levels.** The validated score gives the base level. Context answers (duration, sleep, support, and so on) or a reliable rise since the last check-in can raise a mild or moderate level by one step, and nothing ever lowers it.
- **Plain language, two languages.** English and Telugu on every screen, switchable at any time. All text lives in `data/en.json` and `data/te.json`.
- **Visual feedback.** A score meter, a "what shaped your result" panel, and a progress chart across check-ins.
- **In-app guided support.** For elevated non-crisis results, users can choose a small next step and optionally hear a fixed script read aloud by their device. This in-app flow does not listen or place calls and is not a therapist.
- **Optional AI voice conversation.** Eligible adults can start a consented, turn-based browser conversation about their result. It is disabled by default, uses Google Gemini for speech recognition, replies, and speech synthesis, and is not a phone call or clinical service.
- **Privacy.** No names, phone numbers or accounts. Results are stored under a random anonymous ID, the optional note is never stored, and users can delete their saved scores.
- **Reminders.** Opt-in email reminder 14 days later, sent once, with an unsubscribe link. Reminder emails are stored separately and cannot be linked to anyone's scores.

## Quick start (Windows, PowerShell)

```powershell
git clone https://github.com/KallamGopika123/mindmitra.git
cd mindmitra
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

On Mac or Linux, activate with `source venv/bin/activate`.

## Run the tests

```powershell
python -m pytest
```

The [GitHub Actions test workflow](.github/workflows/tests.yml) runs on pushes, pull requests, and manual dispatch. It checks dependency consistency, compiles Python files, validates the English and Telugu JSON files, and runs the pytest suite on Windows and Ubuntu with Python 3.12.

## Project structure

```
app.py                  Flask backend: routes, scoring, risk engine
send_reminders.py       Daily script that sends due reminder emails
scripts/
  gemini_smoke_test.py  Bounded Gemini connectivity check; never prints the key
requirements.txt        Python packages
data/
  en.json, te.json      All user-facing text, one file per language
modules/
  safety.py             Safety monitor (English, Telugu, Tinglish)
  reminders.py          Opt-in email reminders
  voice_chat.py         Gated Gemini-backed browser voice session
  followup_retention.py Cleanup for records from the retired phone pilot
static/
  index.html            The single-page web app
  voice-pcm.js          Microphone PCM capture worklet
purge_followups.py      Expiry cleanup for legacy phone-pilot records
tests/                  Automated tests and inline JavaScript syntax check
```

## In-browser AI voice conversation (optional, disabled by default)

Users whose adulthood is verified by a trusted server-side age-assurance integration can optionally start a turn-by-turn voice conversation from the result card. It runs inside the web app; it does not place or simulate a telephone call. It is not started automatically from a score. The initial gate is age 18+, level 2, and non-crisis. Users must consent before their score summary or microphone audio is processed.

The browser streams microphone PCM over a same-origin WebSocket. Gemini 3.5 Transcribe recognizes each turn, Gemini 3.8 Flash generates short, bounded responses, and Gemini 3.8 Flash-Lite TTS speaks replies. A recording is capped at 30 seconds, a session at eight turns and ten minutes. After consent, Gemini receives the live audio, a minimal result summary, and current/recent in-session transcript turns. The model does not receive questionnaire answers, the optional note, browser ID, context, or saved history. MindMitra does not persist audio, transcripts, or replies; temporary Gemini audio uploads are deleted after transcription and text/audio interactions request `store=false`. Provider-side security processing and account terms still apply.

This feature is a private prototype, not clinical or crisis care. It is disabled unless `MINDMITRA_WEB_VOICE_ENABLED=1`, a Gemini paid tier and terms are approved, the deployment is adult-only, a trusted age-assurance integration is installed, and server settings validate. The app does not currently include an age-assurance provider or authentication; submitted age is self-reported and is not verification. The server fails closed and issues no voice capability unless trusted server code installs the `mindmitra_age_assurance_verifier` Flask extension. Do not treat the deployment environment flag as age verification. Consent is timestamped and versioned server-side after the user acts on the consent UI, but the app has no authenticated identity to prove who consented or that a human saw the disclosure. Set `MINDMITRA_ALLOWED_ORIGINS` to exact canonical app origins; voice authorization rejects unlisted origins rather than trusting the HTTP `Host`. Google's current Gemini API terms restrict use to professional/business purposes, prohibit consumer use and clinical/medical advice, and prohibit services likely to be accessed by minors. MindMitra is a consumer mental-health screening app with teen flows. Adult-only hosting addresses only the under-18 restriction; it does not resolve the consumer-use or medical-advice restrictions. Do not enable Gemini for this use unless Google confirms in writing that the exact use is permitted, or the project switches to a provider whose terms permit it. A disclaimer or operator flag alone does not establish compliance. It is unavailable in public-demo mode. HTTPS is required in deployment for microphone access; the same-origin WebSocket requires WSS. Never put provider credentials in browser code.

### Local configuration

Create an ignored `.env` file from the example if needed:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env } else { Write-Output ".env already exists; leaving it unchanged." }
```

On the trusted server only, set `MINDMITRA_WEB_VOICE_ENABLED=1` and the Gemini settings listed in `.env.example` only after Google confirms the exact consumer mental-health use is allowed, required legal/privacy reviews are complete, and genuine adult verification and authentication are deployed. An adult-only deployment alone is not sufficient. Keep the approval/feature gates at `0` otherwise. No Exotel, Twilio, phone number, OTP, DLT, callback URL, or telecom account is required.

For deployment, use HTTPS, enable WebSockets on the hosting platform, and use a production WSGI server with threads. The local Flask development server is for development only. Provider tests must use synthetic audio after privacy, safety, and language reviews. Automated tests mock Gemini and do not verify account access, billing, speech quality, or Telugu quality.

## Optional browser voice: setup and deployment

The in-browser voice session is disabled by default. For local setup, create an ignored `.env` from the safe template without overwriting an existing file:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env } else { Write-Output ".env already exists; leaving it unchanged." }
```

Set `MINDMITRA_WEB_VOICE_ENABLED=1`, the Gemini settings, and all required approval gates in `.env` only on a trusted adult-only deployment or in the server's secret manager. Do not put credentials in browser code or source control. The feature remains unavailable if settings are incomplete or `MINDMITRA_PUBLIC_DEMO=1`.

For deployment, use HTTPS, enable WebSockets on the hosting platform, and use a production WSGI server with threads. The local Flask development server is for development only. Provider tests must use synthetic audio after privacy, safety, and language reviews. Automated tests mock Gemini and do not verify account access, billing, speech quality, or Telugu quality.

The former Exotel outbound-call and Twilio/Gemini demo integrations have been removed. No phone number, OTP, DLT registration, callback URL, or telecom account is required for browser voice. `purge_followups.py` is retained temporarily only to expire legacy phone-flow records; keep its scheduled job until that legacy retention period has elapsed. Do not delete the screening database or screening history as part of this migration.

### Azure App Service deployment

Use **Linux App Service** with Python 3.12, deploy the repository root, and set `SCM_DO_BUILD_DURING_DEPLOYMENT=1`. Use protected App Service settings or Key Vault references for the Gemini API key and other server settings. Enable **WebSockets** and **HTTPS Only**. Keep SQLite on persistent storage (`MINDMITRA_DB=/home/screening.db`) and use one app instance until the database is migrated to a shared service.

```text
gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 --threads 8 app:app
```

Keep the voice feature disabled until safety, Telugu-language, privacy/security, deployment, provider, intended-use, and under-18 terms reviews are documented. Confirm consent, WSS behavior, microphone controls, paid-tier data handling, provider file deletion, speech quality, logging, and cost in an approved isolated environment using synthetic content. Do not use a public-preview or ngrok tunnel for participant-facing tests.

References: [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms), [Gemini audio](https://ai.google.dev/gemini-api/docs/audio), [Gemini speech generation](https://ai.google.dev/gemini-api/docs/speech-generation), [Interactions API](https://ai.google.dev/gemini-api/docs/interactions), [Azure Python App Service configuration](https://learn.microsoft.com/en-us/azure/app-service/configure-language-python), [Azure App Service app settings and Key Vault references](https://learn.microsoft.com/en-us/azure/app-service/configure-common?tabs=portal), and [Flask-Sock supported servers](https://flask-sock.readthedocs.io/en/latest/web_servers.html).

## Project documentation

Start with the [documentation index](DOCS/00-INDEX.md). Documents are grouped by project lifecycle; each states whether it describes current behavior or a proposal.

Execution and deployment deliverables:

- [Project audit](DOCS/09-project-reports/PROJECT_AUDIT_REPORT.md)
- [Implementation changelog](DOCS/09-project-reports/IMPLEMENTATION_CHANGELOG.md)
- [Gemini integration status](DOCS/09-project-reports/GEMINI_INTEGRATION_REPORT.md)
- [Voice test evidence](DOCS/09-project-reports/VOICE_AI_TEST_REPORT.md)
- [Security audit](DOCS/09-project-reports/SECURITY_AUDIT_REPORT.md)
- [Azure deployment preparation](DOCS/09-project-reports/AZURE_DEPLOYMENT_GUIDE.md)
- [Environment setup](DOCS/09-project-reports/ENVIRONMENT_SETUP_GUIDE.md)
- [Final readiness classification](DOCS/09-project-reports/FINAL_PROJECT_READINESS_REPORT.md)
- [Academic demo workflow](DOCS/09-project-reports/ACADEMIC_DEMO_WORKFLOW.md)

## How the risk level is decided

| Step | Rule |
|---|---|
| Base level | PHQ-9: 5, 10 and 15 mark mild, moderate and severe. GDS-15: a score of 5 or more is a positive screen |
| Context | 3 or more risk factors raise a mild or moderate level by one step |
| Trend | A reliable rise since the last check-in (PHQ-9: 6 points, GDS-15: 4 points) raises it by one step |
| Safety | A "yes" to the safety question, item 9 above zero, or a crisis phrase in the note shows helplines and sets the level to at least moderate (severe for a "yes") |
| Never lowered | Context and trend can only raise the level |

## Safety and privacy

- Safety decisions are rule-based so they can be explained and tested.
- The monitor deliberately leans toward flagging. A missed crisis is worse than an extra helpline.
- The note typed by a user is scanned and **never stored or logged**.
- The `reminders` table holds only an email, language, due date and token. The `results` table holds no email.
- Helplines and settings should be re-verified before any demo or study.

## Reminders

By default the reminder script runs in **test mode** and writes each email as a text file in an `outbox` folder:

```powershell
python send_reminders.py                    # sends what is due today
python send_reminders.py --pretend-days 14  # act as if 14 days have passed (for testing)
```

To send real emails, set these environment variables first (never commit passwords):

```powershell
$env:MINDMITRA_MAIL_MODE="smtp"
$env:SMTP_HOST="smtp.gmail.com"
$env:SMTP_PORT="587"
$env:SMTP_USER="you@gmail.com"
$env:SMTP_PASSWORD="your-app-password"
$env:MAIL_FROM="MindMitra <you@gmail.com>"
$env:APP_URL="https://your-deployed-link"
```

Run `send_reminders.py` once a day with Windows Task Scheduler or a cron job.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `MINDMITRA_DB` | Path of the SQLite database | `screening.db` next to `app.py` |
| `MINDMITRA_PUBLIC_DEMO` | Show a public-preview warning and disable email reminder collection and browser voice | unset |
| `MINDMITRA_WEB_VOICE_ENABLED` | Enable optional in-browser Gemini voice when all approval and server settings validate | `0` / unset |
| `MINDMITRA_GEMINI_PAID_TIER_CONFIRMED` | Operator confirms paid-tier use for real-user content | `0` |
| `MINDMITRA_GEMINI_TERMS_APPROVED` | Operator confirms current terms/privacy review | `0` |
| `MINDMITRA_GEMINI_ADULT_ONLY_DEPLOYMENT` | Operator confirms this is an isolated adult-only deployment | `0` |
| `GEMINI_API_KEY` | Server-side Gemini credential | none; voice unavailable |
| `GEMINI_CHAT_MODEL`, `GEMINI_STT_MODEL`, `GEMINI_TTS_MODEL` | Gemini reply, speech-recognition, and speech-synthesis models | `gemini-3.8-flash`, `gemini-3.5-transcribe`, `gemini-3.8-flash-lite-tts` |
| `GEMINI_VOICE_EN`, `GEMINI_VOICE_TE` | Gemini spoken-response voice IDs | `Kore` |
| `MINDMITRA_MAX_TURNS`, `MINDMITRA_MAX_AUDIO_SECONDS` | Maximum voice turns and seconds per recording | `8`, `30` |
| `MINDMITRA_MAIL_MODE` | `console` (write files) or `smtp` (real email) | `console` |
| `MINDMITRA_OUTBOX` | Folder for test-mode emails | `outbox` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Mail server settings | none |
| `MAIL_FROM`, `APP_URL` | Sender name and the link placed in emails | `MindMitra <no-reply@localhost>`, `http://127.0.0.1:5000` |

## API routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/ui` | Interface text for a language |
| GET | `/api/track` | Questions for an age |
| POST | `/api/assess` | Score, risk level, tips, trend |
| GET | `/api/result_text` | Result text in another language |
| POST | `/api/check_text` | Safety check of a note (not stored) |
| POST | `/api/history` | Saved scores, trend and chart settings |
| POST | `/api/delete` | Delete a user's saved scores and unused voice capabilities |
| POST | `/api/reminder` | Opt in to a reminder email |
| GET | `/api/unsubscribe` | Unsubscribe link used in emails |
| WS | `/api/voice-session` | Consent-gated, single-use, turn-based browser voice session for an eligible result |


## Limitations

- Screening only. It cannot confirm or rule out depression.
- Telugu text, plain-English wording, safety phrase lists, cut-offs and trend settings need review by a counselor or psychology expert.
- Phrase lists miss indirect wording and flag some harmless sentences.
- The in-app guided support is a short scripted exercise, not an AI agent or emergency service. An optional, disabled-by-default in-browser AI voice conversation is available for eligible adult, non-crisis results. It is a prototype, not clinical or emergency care, and its phrase-based safety scan can miss or misclassify signals. No real phone call is made. Read-aloud uses the browser or device voice feature; its handling depends on that device.
- The teen track uses PHQ-9 items. The official PHQ-A wording should be used before final submission.
- GDS-15 uses a single cut-off because sources disagree about severity bands.
- Not tested with real patients. Test only with consenting adult volunteers.

## Main references

- Kroenke K, Spitzer RL, Williams JBW. The PHQ-9: validity of a brief depression severity measure. J Gen Intern Med. 2001;16(9):606-613.
- Johnson JG, et al. The Patient Health Questionnaire for Adolescents. J Adolesc Health. 2002;30(3):196-204.
- Sheikh JI, Yesavage JA. Geriatric Depression Scale (GDS): recent evidence and development of a shorter version. Clin Gerontol. 1986;5(1-2):165-173.
- Ministry of Health and Family Welfare, Government of India. National Tele Mental Health Programme (Tele-MANAS).

## License

Student academic project. Add a license of your choice before sharing publicly.
