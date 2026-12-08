# MindMitra User and Administrator Guide

**Status:** Draft for current browser app | **Last updated:** 2026-11-28

## 1. What MindMitra is

MindMitra provides a brief English or Telugu screening check and support information. It does not diagnose depression or replace a doctor, counselor, or emergency service.

If a person is in immediate danger in India, the current UI says to call 112. It also lists Tele-MANAS at 14416 or 1800-89-14416. Verify contact details and coverage before public use.

## 2. User guide

1. Open the app and read the consent and privacy text.
2. Select English or Telugu and enter age.
3. If under 13, involve a trusted adult; the app does not show the questionnaire.
4. Answer the screening questions and optional context questions.
5. The optional note can be scanned for safety phrases. Do not use it to enter identifying information.
6. Review the result, explanation, tips, and any safety/help information. The score is a screening result, not a diagnosis.
7. On eligible non-crisis results, the app may offer a short scripted support flow with optional device read-aloud. It does not listen or place calls.
8. Use “See my earlier scores” to review history on this browser. Use “Delete my saved scores” to remove results associated with the current anonymous browser ID.
9. Reminder email is optional. Use the unsubscribe link in the email to remove the pending reminder.

History is tied to browser local storage. Clearing browser storage or changing browsers may make previous results inaccessible.

## 3. Administrator/operator guide

There is no admin dashboard or account system. Operators should:

- maintain a reviewed deployment and contact directory;
- configure database path and email settings through environment variables;
- run the reminder task once daily only after consent and SMTP configuration are verified;
- check the script's sent/failed counts and investigate failures without exposing email or health information;
- restrict filesystem/database access and maintain approved backups;
- review the [runbook](DEPLOYMENT_OPERATIONS_RUNBOOK.md) and [risk plan](../04-security-privacy/RISK_SECURITY_PRIVACY_PLAN.md) before deployment.

Do not use the development server or debug mode in production. Do not inspect users' screening records except under a documented, authorized operational need.

## 4. Known limitations

- Screening cannot confirm or rule out depression.
- The safety phrase scanner may miss indirect expressions and flag benign text.
- Telugu text, plain-language adaptations, cutoffs, and contact resources need qualified review.
- The teen track currently uses PHQ-9 items; age-specific wording requires review.
- The guided support/read-aloud flow is scripted and is not a live agent. An optional browser AI voice prototype may be offered only for eligible results when enabled; it is not clinical care or an emergency service. No outbound-call feature is available.
- No formal account recovery or cross-device history is available.
