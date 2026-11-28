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
- **Guided support.** For elevated non-crisis results, users can choose a small next step and optionally hear a fixed script read aloud by their device. It is not a live call, does not listen, and is not a therapist.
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

There are 171 automated tests covering scoring, risk rules, the safety monitor, translations, plain-language checks, progress tracking, privacy and reminders.

## Project structure

```
app.py                  Flask backend: routes, scoring, risk engine
send_reminders.py       Daily script that sends due reminder emails
requirements.txt        Python packages
data/
  en.json, te.json      All user-facing text, one file per language
modules/
  safety.py             Safety monitor (English, Telugu, Tinglish)
  reminders.py          Opt-in email reminders
static/
  index.html            The single-page web app
tests/                  Automated tests (pytest)
```

## Project documentation

Start with the [documentation index](DOCS/00-INDEX.md). Documents are grouped by project lifecycle; each states whether it describes current behavior or a proposal.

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
| POST | `/api/delete` | Delete a user's saved scores |
| POST | `/api/reminder` | Opt in to a reminder email |
| GET | `/api/unsubscribe` | Unsubscribe link used in emails |


## Limitations

- Screening only. It cannot confirm or rule out depression.
- Telugu text, plain-English wording, safety phrase lists, cut-offs and trend settings need review by a counselor or psychology expert.
- Phrase lists miss indirect wording and flag some harmless sentences.
- The guided support is a short scripted exercise, not an AI agent, live call, or emergency service. Read-aloud uses the browser or device voice feature; its handling depends on that device.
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
