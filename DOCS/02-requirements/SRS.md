# MindMitra Software Requirements Specification

**Status:** Draft baseline | **Last updated:** 2026-11-28 | **Owner:** TBD

## 1. Purpose and system boundary

This specification describes the current Flask web application. It is a screening and support tool, not a diagnostic or treatment system. Proposed voice-agent functionality is not part of the current software requirements.

## 2. User-facing functional requirements

| ID | Requirement |
|---|---|
| FR-01 | The app shall explain consent, privacy limitations, and that screening is not diagnosis before a user begins. |
| FR-02 | The app shall accept ages 5–120 and reject missing, non-numeric, or out-of-range ages. |
| FR-03 | For ages under 13, the app shall direct the child to a trusted adult rather than administer a questionnaire. |
| FR-04 | For ages 13–59, the app shall present nine PHQ-9 response items; for ages 60–120, it shall present 15 GDS items. |
| FR-05 | The app shall provide English and Telugu UI/question text and allow language switching. |
| FR-06 | The app shall calculate the instrument score and base level using the configured cutoffs in the application. |
| FR-07 | The app shall allow context answers to raise a mild/moderate level under the documented risk-factor rule; context shall not lower the score-based level. |
| FR-08 | The app shall compare the current score with the previous check-in for the same instrument and apply the configured reliable-worsening rule. |
| FR-09 | A safety-question yes, PHQ-9 item 9 above zero, or detected concern in the optional note shall set the crisis flag and show the localized help text. |
| FR-10 | The optional note shall be scanned for safety phrases and shall not be stored in the results table. |
| FR-11 | The app shall display result text, tips, score visualization, context factors, and available trend/history. |
| FR-12 | The app shall permit a user to review and delete scores associated with the anonymous browser ID. |
| FR-13 | The app shall allow an optional 14-day email reminder and provide an unsubscribe route. Reminder data shall not be joined to results by user ID. |
| FR-14 | The app may show a fixed scripted support flow and browser/device read-aloud. It shall not represent this feature as a live call, therapist, or AI agent. |

## 3. Business rules

- Track mapping: `<13` child referral; `13–17` teen PHQ; `18–59` adult PHQ; `60–120` older adult GDS.
- PHQ-9 total range: 0–27; configured cutoffs: 5, 10, and 15.
- GDS-15 total range: 0–15; configured positive-screen cutoff: 5.
- Context risk factors are duration of at least four weeks, poor sleep, no support, substance use, prior history, and difficulty functioning. Three or more may raise a mild/moderate level by one.
- A reliable worsening may raise a mild/moderate level by one: PHQ-9 change at least +6; GDS-15 change at least +4.
- Context and trend do not lower the base level.
- PHQ item 9 above zero or a medium text-monitor result sets at least moderate crisis level; explicit safety-question yes or high monitor result sets severe.
- These values are design settings and require qualified review; they are not a validated clinical risk algorithm.

## 4. Non-functional requirements

- **Privacy:** Do not persist the free-text note; keep reminder data separate from screening results.
- **Localization:** English and Telugu keys and schema must remain aligned.
- **Reliability:** Invalid user inputs return an error rather than a success-shaped result.
- **Accessibility:** Forms must be keyboard operable, readable, and expose result/help content to assistive technology; verify with an accessibility review.
- **Maintainability:** User-visible text remains in the language JSON files; scoring rules remain test-covered.
- **Security:** Do not expose secrets in source control. The current development server is not a production deployment.
- **Performance/availability:** Production targets are TBD; no service-level objective is currently defined.

## 5. Data and persistence

- Results table: anonymous `uid`, timestamp, track, score, level, and JSON context.
- Reminders table: random token, email, language, and due timestamp; no result UID.
- Browser stores an anonymous ID and language in local storage.
- The optional note is sent to API routes for scanning/assessment but is not inserted into SQLite by application code.
- No formal database migration system or retention/expiry policy is currently implemented.

## 6. Error behavior

- Invalid age or unsupported assessment fields should return HTTP 400 with a JSON error where handled by the route.
- Invalid reminder email returns HTTP 400 with `{"error":"invalid_email"}`.
- Malformed JSON may be handled by Flask before route-level error handling; a consistent JSON error envelope is an improvement requirement.
- Unknown language codes fall back to English.

## 7. Acceptance and traceability

Functional requirements are covered by pytest modules under `../../tests/`. The [test strategy](../06-engineering/TEST_STRATEGY_TEST_CASES.md) maps important behavior to tests and release checks. Clinical/content assumptions remain pending external review and cannot be accepted by software tests alone.
