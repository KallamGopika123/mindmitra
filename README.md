# MindMitra

An age-adaptive, bilingual (**English** and **Telugu**) mental-wellness **screening, risk classification, and follow-up support** web app.

> **Important:** MindMitra is a screening and support prototype — **not** a medical test or clinical diagnosis. It does **not** replace a doctor, psychologist, counselor, or emergency service.
>
> **If you or someone you know is in immediate danger, call `112`. In India, call Tele-MANAS on `14416` (or `1800-89-14416`).**

---

## Key Features (Summary)

- **Age-adaptive screening:** Child referral (<13), PHQ-9 (13–59), GDS-15 (60+).
- **Deterministic scoring & risk rules:** Context risk factors (3+ raise level 1/2 by +1) and reliable longitudinal trends raise risk when warranted — never lower it.
- **Safety first:** Pre-screen self-harm question, PHQ-9 item 9 flag, and rule-based text safety monitor (English, Telugu script, Tinglish). Optional notes are **never stored or logged**.
- **English & Telugu:** Complete UI parity with plain-language checks (Flesch-Kincaid grade ≤ 6).
- **OpenAI Realtime voice assistant (optional, adult 18+, Level 2 non-crisis only):** Direct browser WebRTC with ephemeral server-minted tokens, fail-closed sideband safety monitoring, revocable consent, and a safe **Simulated Preview** mode when live voice is off.
- **Privacy & optional auth:** Anonymous UUID mode by default, plus optional `scrypt` account authentication & strict ownership isolation (`MINDMITRA_AUTH_REQUIRED=1`).
- **Opt-in reminders:** Decoupled 14-day email reminders (safe local `outbox/` mode by default; hardened SMTP sender optional).
- **Production engineering:** Pluggable Redis shared state, encrypted SQLite backups + verified restore, structured redacted JSON logging, alerting webhook, CSP/security headers, Playwright Chromium E2E, and `pip-audit`.

For the full feature-by-feature specification and verification status, see **[`docs/FEATURES_SPECIFICATION.md`](docs/FEATURES_SPECIFICATION.md)**.

---

## How to Start the Project & Services (With Why Each Step Exists)

MindMitra uses a **single Python Flask server** that serves **both** the backend API (`/api/*`) and the frontend web app (`static/index.html` + `static/realtime-voice.js`). You do **not** need a separate Node/React frontend dev server.

### Step 1 — Clone the repository and open the folder
```powershell
git clone https://github.com/KallamGopika123/mindmitra.git
cd mindmitra
```
**Why:** Downloads the project code and puts your terminal in the project root so relative paths like `.env`, `data/`, `static/`, and `screening.db` resolve properly.

### Step 2 — Create and activate a Python virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(On macOS/Linux: `source .venv/bin/activate`)*  
**Why:** Isolates MindMitra's Python packages from your system Python so versions never clash with other projects on your computer.

### Step 3 — Install Python dependencies
```powershell
pip install -r requirements.txt
```
**Why:** Installs Flask (web server), `python-dotenv` (reads `.env`), `httpx` (calls OpenAI Realtime API server-side), `cryptography` (encrypts SQLite backups), `pytest` (runs automated tests), and other required libraries.

### Step 4 — Create your local `.env` configuration file
```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```
**Why:** `.env` stores local settings and secrets (like `OPENAI_API_KEY`) safely outside Git. `.env.example` contains only safe placeholders. All voice approval gates start at `0` so **no paid OpenAI calls or real emails happen by accident**.

### Step 5 — Start the main MindMitra server (required)
```powershell
python app.py
```
Open **`http://127.0.0.1:5000`** in your browser (or inside Antigravity IDE via `Ctrl+Shift+P` → **Simple Browser: Show** → `http://127.0.0.1:5000`).  
**Why:** Starts the Flask server that serves the web UI, runs the screening/scoring engine, handles safety checks, manages SQLite storage, and mints temporary voice tokens when live voice is enabled.

### Step 6 — Verify the server is healthy (optional quick check)
Open these URLs in your browser or curl:
- `http://127.0.0.1:5000/healthz` → `{"status": "ok"}`
- `http://127.0.0.1:5000/readyz` → `{"status": "ready", "rate_limiter": "memory", "uptime_seconds": ...}`
- `http://127.0.0.1:5000/api/voice/status` → safe non-secret voice mode/config status

**Why:** Confirms the server is alive (`/healthz`), can open SQLite and shared state (`/readyz`), and reports whether voice is in `mock_preview` or `live` mode without ever revealing any API key.

---

### Optional Supporting Services (Start Only When Needed)

#### A. Reminder email worker (`send_reminders.py`)
```powershell
python send_reminders.py                    # send reminders due today (safe console/outbox mode)
python send_reminders.py --pretend-days 14  # simulate 14 days later for local testing
```
**Why:** MindMitra sends due 14-day check-in reminders as a separate scheduled job instead of blocking user web requests. In default `console` mode it writes text files to `outbox/` so no real email leaves your machine. Set `MINDMITRA_MAIL_MODE=smtp` plus `SMTP_*` variables only when you want real emails sent.

#### B. Encrypted SQLite backup job (`scripts/backup_db.py`)
```powershell
python scripts/backup_db.py --generate-key                                # create a Fernet key once
python scripts/backup_db.py --db screening.db --encrypt --keep-days 14    # back up + verify + prune
python scripts/backup_db.py --restore backups\<file>.db.enc --target screening.db
python scripts/backup_db.py --schedule-help                               # Task Scheduler & cron commands
```
**Why:** Uses SQLite's online `.backup()` API so backups are safe even while Flask is running, encrypts copies with Fernet (`MINDMITRA_BACKUP_KEY`), checks integrity (`PRAGMA integrity_check`), and never deletes the last valid backup.

#### C. Redis shared state (multi-worker production only)
Set these in `.env` or your production environment:
```env
MINDMITRA_REDIS_URL=redis://localhost:6379/0
MINDMITRA_REQUIRE_REDIS=1
```
**Why:** In single-process local development, in-memory rate limiting and monitor state work automatically with **zero Redis required**. When running multiple Gunicorn workers in production, Redis shares rate limits and sideband safety-monitor state across all workers — and fails closed if Redis goes down.

#### D. Enabling Live OpenAI Realtime Voice (explicit authorization only)
Live voice is **off by default** and shows **Simulated Preview** on eligible **adult (18+), Level 2 (Moderate), non-crisis** result cards.  
To turn on live voice in an approved adult-only deployment, **all** of these server-side variables must be set:
```env
OPENAI_API_KEY=sk-...                              # server-side only; never put in frontend
MINDMITRA_WEB_VOICE_ENABLED=1
MINDMITRA_OPENAI_TERMS_APPROVED=1                  # after policy/privacy/legal sign-off
MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT=1           # adult-only (18+) hosting confirmed
MINDMITRA_REALTIME_SIDEBAND_REQUIRED=1             # fail closed if safety monitor disconnects
MINDMITRA_ALLOWED_ORIGINS=https://your-domain.com  # exact canonical origin(s)
MINDMITRA_AGE_ASSURANCE_PROVIDER=signed_assertion  # real upstream gateway verifier
MINDMITRA_AGE_ASSURANCE_SECRET=<32+-char-secret>
```
**Why:** MindMitra is a non-clinical wellness tool with teen flows. These gates ensure no billable API call runs by mistake, minors never get live AI voice without verified safeguards, and every live session has fail-closed server-side crisis monitoring.

*(Tip: When testing the UI, the AI voice card only appears for **age 18+**, **Level 2 / Moderate**, **non-crisis** results. If 3+ orange risk factors push Level 2 up to **Level 3**, the voice card is intentionally hidden to direct the user straight to human/emergency help.)*

---

## Running All Tests & Quality Checks

```powershell
python -m pip check                                # verify no broken package dependencies
python -m pip_audit --requirement requirements.txt # scan packages for known CVEs
python -m compileall -q app.py send_reminders.py purge_followups.py modules scripts tests
node tests/check_frontend_syntax.cjs               # verify JS syntax in HTML + realtime-voice.js
node tests/test_realtime_frontend.cjs              # run frontend voice-controller unit tests
python -m pytest -q                                # run full backend test suite
python tests/e2e_playwright.py                     # run Chromium E2E tests (with app.py running)
```
**Why:** Every command catches a different class of defect — broken dependencies, vulnerable packages, syntax errors, business-logic/safety regressions, and real browser layout/JS/CSP issues.

*(If Playwright Chromium is not yet installed: `python -m playwright install chromium`.)*

---

## Production Deployment

Use HTTPS behind a reverse proxy and run with Gunicorn instead of `python app.py` (which uses Flask's development server):

```bash
gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 --threads 8 app:app
```

Required production settings:
- `MINDMITRA_ENV=production` and `MINDMITRA_FORCE_HTTPS=1` (enables `Secure` cookies and HSTS)
- `MINDMITRA_DB=/persistent/screening.db` (persistent volume)
- `MINDMITRA_REDIS_URL` + `MINDMITRA_REQUIRE_REDIS=1` (shared state across workers)
- Secrets stored in a secret manager (e.g., Azure Key Vault), never committed `.env` files
- Scheduled daily `scripts/backup_db.py --encrypt` and `send_reminders.py`

---

## Project Structure

```text
app.py                         Flask backend: API routes, scoring, risk engine, security headers
send_reminders.py              Scheduled job for due reminder emails
purge_followups.py             Cleanup job for legacy phone-pilot records
scripts/
  backup_db.py                 Online SQLite backup, Fernet encryption, retention, and restore
modules/
  safety.py                    Rule-based crisis & prompt-override scanner (EN, TE, Tinglish)
  openai_realtime.py           OpenAI Realtime WebRTC provider + sideband safety monitor
  voice_chat.py                Voice capability tokens, consent, rate limiting, orchestration
  age_assurance.py             Fail-closed age-assurance adapter (signed HMAC assertions)
  auth.py                      Optional scrypt account auth & session ownership binding
  shared_state.py              In-memory (dev) / Redis (prod) rate limiter & monitor store
  observability.py             Structured JSON redacting logger & alert webhook hook
  reminders.py                 Opt-in reminders, retries, and decoupled delivery status
data/
  en.json, te.json             All English and Telugu user-facing copy
static/
  index.html                   Single-page web app
  realtime-voice.js            WebRTC + Simulated Preview voice client
tests/                         pytest suites, Node unit/syntax checks, Playwright E2E
docs/                          Feature spec, migration, readiness, and completion reports
```

---

## API Routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | MindMitra web app |
| GET | `/healthz`, `/readyz` | Liveness and DB + shared-state readiness checks |
| GET | `/api/ui` | Localized UI strings, public-demo notice, and voice mode |
| GET | `/api/track` | Age-appropriate questionnaire items |
| POST | `/api/assess` | Deterministic score, level, trend, crisis flag, optional voice token |
| GET | `/api/result_text` | Re-fetch result copy when switching language |
| POST | `/api/check_text` | Immediate safety scan of note (never stored/logged) |
| POST | `/api/history`, `/api/delete` | Read or delete own saved scores (bound to session when authenticated) |
| POST/GET | `/api/auth/register`, `/login`, `/logout`, `/me` | Optional account authentication & session management |
| POST | `/api/reminder`, GET `/api/unsubscribe` | Opt-in 14-day email reminder & unsubscribe |
| GET | `/api/voice/status` | Safe non-secret voice configuration status |
| POST | `/api/voice-consent`, `/api/voice-consent/revoke` | Record or revoke explicit voice consent |
| POST | `/api/voice/realtime-token` | Mint short-lived OpenAI Realtime ephemeral credential |
| POST | `/api/voice/monitor/{start,status,check,stop}` | Fail-closed server-side sideband safety monitoring |

---

## Key Documentation

- [`docs/FEATURES_SPECIFICATION.md`](docs/FEATURES_SPECIFICATION.md) — Complete feature specification & status
- [`docs/PRODUCTION_READINESS_REPORT.md`](docs/PRODUCTION_READINESS_REPORT.md) — Production security & QA report
- [`docs/OPENAI_REALTIME_MIGRATION_REPORT.md`](docs/OPENAI_REALTIME_MIGRATION_REPORT.md) — Gemini → OpenAI Realtime migration details
- [`docs/FIXES_AND_IMPROVEMENTS.md`](docs/FIXES_AND_IMPROVEMENTS.md) — Engineering changes log
- [`docs/FINAL_END_TO_END_COMPLETION_REPORT.md`](docs/FINAL_END_TO_END_COMPLETION_REPORT.md) — Final test results & legacy Gemini cleanup list
- [`docs/REMAINING_EXTERNAL_BLOCKERS.md`](docs/REMAINING_EXTERNAL_BLOCKERS.md) — Pending external/approval items
- [`DOCS/00-INDEX.md`](DOCS/00-INDEX.md) — Earlier project lifecycle documentation

---

## License

Student academic project. Add a license of your choice before publishing publicly.
