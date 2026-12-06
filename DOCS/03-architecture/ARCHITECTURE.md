# MindMitra Architecture

**Status:** Current-state architecture with a proposed voice follow-up | **Last updated:** 2026-12-06 | **Owner:** TBD

## 1. System context

```text
Browser
  ├─ HTML/CSS/JavaScript single-page UI
  ├─ localStorage: anonymous browser ID and language
  └─ same-origin HTTP/JSON
       ↓
Python / Flask application
  ├─ age track, scoring, risk and trend rules
  ├─ English/Telugu JSON content
  ├─ rule-based safety text scanner
  ├─ reminder service
  └─ SQLite database
       ├─ results
       └─ reminders (separate table; no result UID)

Scheduled operator task → send_reminders.py → console outbox or SMTP
```

The current app is a browser-based Flask application. The repository does not contain the Android source referenced by earlier versions of the voice-agent blueprint.

## 2. Components

| Component | Current responsibility |
|---|---|
| `app.py` | Flask routes, age mapping, instrument scoring, risk/trend rules, result text, SQLite results access. |
| `static/index.html` | Single-page user interface, browser state, forms, charts, progress, and scripted support/read-aloud UI. |
| `data/en.json`, `data/te.json` | Localized UI, context options, questionnaires, tips, crisis text, and reminder copy. |
| `modules/safety.py` | Rule-based scan for configured English, Telugu, and Tinglish patterns; returns risk tier/hits, not original text. |
| `modules/reminders.py` | Reminder persistence, email composition, console and SMTP senders. |
| `send_reminders.py` | One-shot command intended to run on a schedule to send due reminders. |
| `tests/` | pytest coverage for scoring, API, safety, trend, privacy, localization, visuals, and reminders. |

## 3. Important data flows

1. The browser requests language content and question tracks from Flask.
2. The browser submits answers, context, optional note, language, and anonymous ID to `/api/assess`.
3. Flask scans the note, calculates score/risk/trend, writes results and context to SQLite, then returns result text and history. The note itself is not written to the results table.
4. History and delete requests use the same client-provided anonymous ID. This is not account authentication.
5. Reminder email is stored separately and sent by the scheduled script; reminder data is not linked to the result UID.

## 4. Trust boundaries and limitations

- The browser and client-supplied UID are untrusted; there is no login or server-side user identity.
- SQLite is the only persistence layer in the current baseline. No migrations, encryption-at-rest configuration, or production backup service are defined here.
- The development server in `app.py` runs with Flask debug enabled. It must not be used as a production server.
- Safety scanning is phrase-based; it can miss indirect language and flag benign/negated text. It is not a clinical risk assessment.
- The app uses user-provided notes only for the current request; infrastructure logging and deployment behavior must be reviewed separately.

## 5. Proposed AI calling follow-up (not implemented)

The proposed direction is an outbound, user-requested AI follow-up after screening. The detailed product and safety proposal is in [MINDMITRA_AGENT_BLUEPRINT.md](MINDMITRA_AGENT_BLUEPRINT.md). No calling endpoint, call queue, telephony provider, speech service, or LLM integration currently exists.

The proposed boundary is:

```text
Browser → existing assessment → result and safety information
   └→ explicit call opt-in → MindMitra backend eligibility gate
                              → queued call job → outbound-call worker
                              → telephony provider → answered call
                              → speech service + constrained LLM
```

The backend, not the LLM, owns consent, eligibility, call scheduling, call status, and safety transitions. The LLM may support a bounded conversation only after the person answers and reconfirms consent. It must not place calls, perform screening-risk decisions, or invoke emergency services.

An urgent safety signal must not cause an automatic AI call. The emergency path, eligibility policy, age scope, client platform, providers, data retention, and any human handoff remain open and block launch. The current browser-generated UID is not authentication; it cannot by itself authorize a call request.

## 6. Architecture decisions and open items

- Current baseline is Flask + browser JavaScript + SQLite.
- English and Telugu content is kept outside Python in JSON files.
- The proposed voice follow-up is not part of the current application; web/Android client choice remains open.
- See [Project Plan and Decision Log](../05-project-management/PROJECT_PLAN_DECISION_LOG.md) for status and owners.
