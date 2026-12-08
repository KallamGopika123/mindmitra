# MindMitra Product Requirements Document

**Status:** Draft baseline | **Last updated:** 2026-12-06 | **Product owner:** TBD | **Review note:** This is a wellbeing-screening product, not a clinically validated service.

## 1. Product summary

MindMitra is a bilingual web application that offers age-adaptive depression screening and follow-up support. It presents plain-language PHQ-9-based items for users aged 13–59 and GDS-15 items for users aged 60–120. Users under 13 are directed to involve a trusted adult. The wording and translations have not been clinically validated.

MindMitra is a screening and support tool only. It does not diagnose, provide medical advice, or replace a qualified professional or emergency service.

## 2. Problem and intended users

People may want a private, simple way to reflect on their mood and see whether it may be helpful to seek support. The product is intended for English- or Telugu-speaking people using the web app, plus the trusted adults or professionals they choose to involve.

The app must not assume that a score explains a person's experience. Check-ins are currently saved under an anonymous browser ID; users can review and delete those results. Email reminders are separately opt-in.

## 3. Goals

- Provide a clear, age-adaptive screening flow in English and Telugu.
- Explain scores and limitations in plain language.
- Show safety information when the safety question, PHQ-9 item 9, or optional note indicates concern.
- Let users review and delete check-in history associated with their anonymous browser ID.
- Keep reminder email data separate from screening results.
- Make the current web application understandable, testable, and supportable.

## 4. Non-goals

- Diagnosing or ruling out depression or another condition.
- Replacing a clinician, counselor, trusted person, crisis hotline, or emergency response.
- Predicting suicide or self-harm risk with clinical reliability.
- Storing names, phone numbers, or optional free-text notes with screening results.
- Contacting a user without explicit opt-in, or contacting their contacts or emergency services.
- Placing or simulating an outbound telephone call. The optional voice feature is an in-browser conversation started by the user, not a call.

## 5. Product capabilities in the current baseline

- Consent and age selection, with a trusted-adult referral for ages under 13.
- PHQ-9 and GDS-15 question tracks with English and Telugu text.
- Context questions, result explanations, tips, score meter, and trend chart.
- Rule-based safety text scan in English, Telugu script, and Telugu written in Latin characters.
- Optional scripted support choices and device read-aloud in the browser; this is not a call, does not listen, and is not an AI agent.
- An optional, turn-based AI voice conversation about the result for eligible adults with non-crisis results. It requires explicit consent and is disabled by default.
- Anonymous browser ID for progress history and a delete-history action.
- Optional 14-day email reminder with unsubscribe support.

## 6. Optional in-browser voice pilot (disabled by default)

Eligible adults may start a turn-based voice conversation from the score card. The user must explicitly consent before microphone audio and a minimal result summary are sent to Google Gemini. The browser sends microphone PCM to a same-origin Flask WebSocket; Gemini 3.5 Transcribe recognizes it, Gemini 3.8 Flash generates a short reply, and Gemini 3.8 Flash-Lite TTS returns audio. Gemini file uploads are deleted after transcription; interactions use `store=false`. The service does not place or simulate a phone call.

The initial eligibility gate is adult (18+), level 2, and non-crisis. Crisis results do not start the conversation. A phrase scanner and a conservative model check can stop a concerning speech turn, but neither is reliable crisis detection; the system provides no emergency dispatch or human handoff. MindMitra does not persist audio, transcripts, or AI replies, but Google provider terms and limited safety/security retention still apply. Google's current Gemini API terms restrict use to professional/business purposes, prohibit consumer use and clinical/medical advice, and prohibit services likely accessed by people under 18. MindMitra is a consumer mental-health screening app with teen flows. Adult-only hosting addresses only the under-18 restriction; it does not resolve the consumer-use or medical-advice restrictions. Keep Gemini disabled unless Google confirms in writing that this exact use is permitted, or the project switches to a provider whose terms permit it. Keep the feature off until safety, Telugu-language, privacy/security, and provider reviews in the [risk plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md) are complete. See the [browser voice blueprint](../03-architecture/MINDMITRA_AGENT_BLUEPRINT.md).

## 7. Success measures (proposed)

Measure product usability and reliability, not treatment outcomes:

- Users can complete each supported screening flow without a technical error.
- Users can find the screening limitation and emergency-help information.
- English and Telugu flows expose matching fields and equivalent safety controls.
- Automated tests pass for scoring, safety rules, history deletion, reminders, and translations.
- Usability sessions with consenting participants identify no blocking comprehension or accessibility issues.

Targets, measurement methods, and a review owner are TBD. Do not claim improved mental-health outcomes without an appropriate study.

## 8. Constraints and assumptions

- Current client: browser-based HTML/CSS/JavaScript served by Flask.
- Current backend: Python/Flask; persistence: SQLite.
- Current languages: English and Telugu.
- The database uses an anonymous client-supplied ID; there is no account or authentication system.
- Telugu wording, modified/plain-language question text, thresholds, and safety phrases require qualified review.
- Deployment platform, production data-retention policy, and public launch plan are not defined.

## 9. Open decisions

- Intended launch platform and hosting environment.
- Telephony, speech, and LLM providers; target region; age eligibility; consent wording; and call timing/retry policy for the proposed follow-up.
- Qualified clinical and Telugu-language reviewers.
- Production access controls, retention limits, backup policy, and incident-response owner.
- Final product success targets and accessibility standard.
