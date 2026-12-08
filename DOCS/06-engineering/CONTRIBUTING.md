# Contributing to MindMitra

**Status:** Contributor guidance | **Last updated:** 2026-11-28

## Before making a change

1. Read the root [README](../../README.md), [MVP scope](../01-product/MVP_SCOPE.md), and relevant requirements such as the [SRS](../02-requirements/SRS.md).
2. Check the existing tests and implementation before changing behavior.
3. Keep changes focused. For screening, safety, privacy, and reminder behavior, include a focused regression test.
4. Do not use real patient data or place secrets, passwords, API keys, or personal data in source control, tests, screenshots, logs, or documentation.

## Local setup

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest
python app.py
```

The app is then available at `http://127.0.0.1:5000`. The development server is for local work only.

## Change expectations

- Preserve the current Python/Flask, vanilla browser JavaScript, and SQLite patterns unless an approved decision changes them.
- Put user-facing copy in both `data/en.json` and `data/te.json`; preserve matching keys and placeholders.
- Keep API and data documentation aligned with actual routes and persisted fields.
- Changes to questionnaire wording, scoring thresholds, crisis behavior, safety phrases, or user-facing clinical claims require qualified review; tests alone are not clinical approval.
- Keep the optional browser voice feature disabled until safety, eligibility, provider, language, and privacy reviews are approved. Any change to its result context, retention, or human-escalation claims requires renewed review.
- Update the relevant document in `DOCS/` when behavior, configuration, interfaces, or release operation changes.

## Pull request checklist

- [ ] Scope and rationale are clear.
- [ ] Tests cover the behavior changed; `python -m pytest` passes.
- [ ] English and Telugu copy are aligned and reviewed.
- [ ] No secrets, real personal data, or sensitive payloads are added.
- [ ] Privacy, crisis, and accessibility effects are stated.
- [ ] Related docs and changelog are updated.
- [ ] Any clinical/content change has a named qualified reviewer or is marked pending review.

## Reporting issues

Provide a minimal reproduction, expected/actual behavior, environment, and relevant test output. Do not include real screening answers, notes, names, email addresses, or credentials in issue reports.
