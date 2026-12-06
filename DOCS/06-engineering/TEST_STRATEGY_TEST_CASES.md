# MindMitra Test Strategy and Test Cases

**Status:** Draft baseline | **Last updated:** 2026-11-28 | **Automation:** pytest

## 1. Test objectives

- Verify scoring and risk rules are deterministic and do not mix instruments.
- Verify API validation, history/deletion, reminder behavior, and note non-persistence.
- Verify English/Telugu structures and safety content remain aligned.
- Verify plain-language constraints and UI chart data.
- Prevent a release from implying clinical validation or safety guarantees not established by tests.

## 2. Test levels

| Level | Current approach |
|---|---|
| Unit | Direct tests of scoring, risk, trend, safety phrase scan, reminder helpers, and chart configuration. |
| API integration | Flask test client with temporary SQLite database. |
| Content/localization | Compare English/Telugu keys, placeholders, scripts, helpline content, and question counts. |
| UI/manual | Browser smoke checks for the consent flow, questionnaire, results, history, and delete behavior. No dedicated automated browser suite is configured. |
| Clinical/field evaluation | Not performed. Requires qualified professional review and informed, consented usability work. |

## 3. Existing automated suite

Run:

```powershell
python -m pytest
```

At the last recorded baseline, the suite collected 171 tests. Confirm the current count and result in CI or before each release; counts may change.

## 4. Core test cases

| ID | Scenario | Expected result |
|---|---|---|
| T-01 | Age below 13 | Return child/trusted-adult flow; do not present PHQ/GDS. |
| T-02 | Age outside 5–120 or non-numeric | Reject with client-visible validation error. |
| T-03 | Valid teen/adult age | Return nine PHQ items and four answer choices. |
| T-04 | Valid older-adult age | Return 15 GDS items and binary choices; score keyed items correctly. |
| T-05 | PHQ score at each configured cutoff | Return expected base level and chart settings. |
| T-06 | GDS score below and at positive-screen cutoff | Return configured level; do not imply unvalidated severity bands. |
| T-07 | Three or more contextual factors for mild/moderate level | Raise by at most one; never lower a score-based level. |
| T-08 | Reliable worsening on same instrument | Raise only when configured thresholds and eligible base level are met. |
| T-09 | Prior check-in uses a different instrument | Do not compare/mix PHQ and GDS trends. |
| T-10 | PHQ item 9, safety answer, or detected note phrase indicates concern | Set crisis response as configured and include localized help text. |
| T-11 | Optional note submitted | Scanner returns tier; note is absent from SQLite and application logs. Verify deployed infrastructure logging separately. |
| T-12 | Negated/benign phrase or indirect crisis wording | Record known false-positive/false-negative behavior; do not claim perfect detection. |
| T-13 | Delete saved results | Delete only results for the supplied UID; unrelated UID and reminder rows remain. |
| T-14 | Valid, invalid, duplicate, due, and unsubscribed reminders | Validate storage, email content, one-time send, failure retry, and unsubscribe. |
| T-15 | English/Telugu content change | Keys/placeholders match; Telugu text and required contact content are reviewed. |
| T-16 | Invalid/malformed API payload | Error is returned; no result is saved. Verify error JSON consistency. |
| T-17 | Browser keyboard/mobile use | All actions are reachable, labels/focus are clear, and crisis text is accessible. |

Existing test modules include `test_core.py`, `test_risk.py`, `test_trend.py`, `test_safety.py`, `test_api.py`, `test_privacy_progress.py`, `test_reminders.py`, `test_i18n.py`, `test_plain_language.py`, and `test_visuals.py`.

## 5. Release gates

- All automated tests pass on the supported Python environment.
- No new unreviewed scoring, safety, or questionnaire wording is released.
- English and Telugu changes are reviewed together.
- Crisis content and contact information have a named reviewer and review date.
- Browser tests cover current critical user journeys and deletion/reminder flows.
- Security/privacy and deployment checks in the [risk plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md) are complete for the target environment.
- No release claims diagnosis, clinical risk prediction, or validated effectiveness.

## 6. Future voice-agent evaluation

The proposed feature is an outbound call requested by the user after screening; no call integration is implemented. Before any pilot, evaluate the complete flow, including explicit opt-in, decline/cancel, duplicate requests, number verification, wrong recipient, voicemail, no answer, retry policy, disclosure that the caller is AI, and consent reconfirmation before sensitive discussion.

Evaluate the conversation in English and Telugu for supportive check-in, refusal of advice, silence/interruption, ambiguous distress, self-harm disclosure, immediate danger, and stop-session behavior. Include ASR errors, accents, code-switching, provider failure, and calls outside the selected window. Critical failures—diagnosis, invented resources, method probing, unapproved outbound contact, claiming to dispatch help, exposing screening details, or ignoring an end request—block launch. Use qualified reviewers; do not test with real people in crisis.
