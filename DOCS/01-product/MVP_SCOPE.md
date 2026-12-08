# MindMitra MVP Scope

**Status:** Draft baseline | **Last updated:** 2026-12-06 | **Owner:** TBD

## MVP objective

Deliver a usable bilingual web screening flow that presents age-appropriate questions, explains results without diagnosing, shows safety resources when indicated, and supports anonymous progress review and deletion.

## In scope in the current baseline

- Flask-served single-page web app.
- English and Telugu UI and questionnaire content.
- Age range 5–120: trusted-adult referral under 13; PHQ-9 for ages 13–59; GDS-15 for ages 60–120.
- Screening result, contextual risk factors, reliable-trend adjustment, and safety escalation rules.
- Optional free-text safety scan; the note is processed by the API but not written to the results table.
- Anonymous local browser ID; saved score history, chart, and user-triggered result deletion.
- Optional single email reminder, stored separately from result records, with an unsubscribe token.
- Scripted, optional, in-browser support choices and device read-aloud where supported.
- Optional, user-started, turn-based AI voice conversation for eligible adult non-crisis results; disabled by default.
- Automated pytest suite.

## Explicitly out of scope

- Diagnosis, treatment, therapy, medical advice, or guaranteed crisis detection.
- Outbound calling, SMS/OTP, automated contact, and fake incoming-call screens.
- Accounts, identity verification, clinician dashboard, or a staffed support service.
- Automatic location collection or unreviewed resource lookup.
- Transcript retention, cross-session agent memory, or sending screening answers to an AI model.
- Production certification, clinical validation, or claims of legal/regulatory compliance.

## MVP acceptance criteria

1. Valid ages receive the correct questionnaire track; ages under 13 receive a trusted-adult referral.
2. Invalid ages and malformed assessment answers are rejected.
3. PHQ-9 and GDS-15 scores and documented risk rules are deterministic and tested.
4. English and Telugu UI structures match, and the language can be changed.
5. Relevant safety signals show emergency-help information.
6. Results can be reviewed and deleted using the same anonymous browser ID.
7. Reminder email storage remains separate from screening results and unsubscribe removes the reminder.
8. Automated tests pass and known clinical/content limitations are shown to users/operators.
9. The voice conversation is opt-in, unavailable for crisis results, disabled by default, and does not persist audio or transcripts.

## Release boundary

This scope describes the current project baseline, not a production-ready public service. Before external deployment, complete the reviews and controls in the [risk and privacy plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md) and [deployment runbook](../07-operations/DEPLOYMENT_OPERATIONS_RUNBOOK.md).

## Browser voice status

The score card can offer an optional in-browser AI conversation to adults with eligible level-2, non-crisis results. The user starts it and consents before microphone audio, a minimal score summary, and recent conversation turns are sent to Google Gemini for speech recognition, replies, and spoken responses. There is no phone call, phone number, OTP, or telecom provider. It is disabled by default. Google's current Gemini API terms restrict use to professional/business purposes, prohibit consumer use and clinical/medical advice, and prohibit services likely accessed by minors. MindMitra is a consumer mental-health screening app with teen flows. Adult-only hosting addresses only the under-18 restriction; it does not resolve consumer-use or medical-advice restrictions. Do not enable Gemini without Google's written confirmation that this exact use is allowed, or switch to a provider whose terms permit it. Phrase scanning and model checking are not reliable crisis detection and do not provide emergency dispatch or human handoff. See the [browser voice blueprint](../03-architecture/MINDMITRA_AGENT_BLUEPRINT.md) for scope and known gaps.
