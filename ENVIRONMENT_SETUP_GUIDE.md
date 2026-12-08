# Environment Setup Guide

## Local development (Windows PowerShell)

From `F:\Projects\mindmitra`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m pytest -q
```

The copy step does not overwrite an existing `.env`. Keep `.env` local and private; it is ignored by Git. Never paste key values into source files, screenshots, logs, or documentation.

## Safe local preview

The currently running preview uses a temporary SQLite database, disables dotenv loading and voice, and binds only to loopback. A fresh preview can be started as follows:

```powershell
$env:FLASK_SKIP_DOTENV = '1'
$env:MINDMITRA_PUBLIC_DEMO = '1'
$env:MINDMITRA_WEB_VOICE_ENABLED = '0'
$env:MINDMITRA_DB = Join-Path $env:TEMP ('mindmitra-preview-' + [guid]::NewGuid().ToString('N') + '.db')
python -m flask --app app run --host 127.0.0.1 --port 5083 --no-debugger --no-reload
```

Use fictional assessment answers only. This configuration does not load the `.env` key, enable voice, or make Gemini requests. Do not expose it through ngrok or another public tunnel.

## Voice configuration reference

`.env.example` documents:

- `GEMINI_API_KEY` (server-side only)
- `GEMINI_CHAT_MODEL`, `GEMINI_STT_MODEL`, `GEMINI_TTS_MODEL`
- `GEMINI_VOICE_EN`, `GEMINI_VOICE_TE`
- `MINDMITRA_PUBLIC_DEMO`, `MINDMITRA_WEB_VOICE_ENABLED`, `MINDMITRA_ALLOWED_ORIGINS`
- Paid-tier, terms, and adult-only operator assertions
- Turn/audio bounds

All voice and approval gates default off. Do not enable them unless provider and legal approval, genuine age assurance, authenticated sessions, and a reviewed private deployment are actually in place. The flags are not evidence of those controls.

## Test and deployment commands

```powershell
python -m pip check
node tests/check_frontend_syntax.cjs
python -m compileall -q app.py purge_followups.py modules scripts tests
python -m pytest -q
```

For a single harmless text connectivity check after `GEMINI_API_KEY` and `GEMINI_CHAT_MODEL` are configured:

```powershell
python scripts/gemini_smoke_test.py
```

The script loads `.env` server-side, never prints the key, and returns a nonzero exit code on failure. It uses the same client configuration as the backend: a 30-second per-attempt timeout and at most three total attempts with bounded exponential backoff. On failure it prints a sanitized HTTP/status category and provider message. A successful text check does not verify voice, STT, TTS, or intended-use approval. Gemini requests may be billable; check the project's terms and usage tier before running one. The full Gemini voice test is opt-in and billable; run it only after provider/privacy approval in an isolated synthetic-data environment. See [the Azure guide](AZURE_DEPLOYMENT_GUIDE.md) and [the deployment runbook](DOCS/07-operations/DEPLOYMENT_OPERATIONS_RUNBOOK.md).
