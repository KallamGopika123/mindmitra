# MindMitra Changelog

Changes are recorded by date. This file tracks project/documentation changes; it is not evidence of clinical validation.

## Unreleased

- Prepared professional project documentation under `DOCS/`.
- Clarified that the current repository is a Flask/browser app and the referenced Android/ElevenLabs implementation is not present here.
- Replaced both previous phone integrations with an optional, user-started, in-browser voice session using Azure Speech and Azure OpenAI.
- Added a disabled-by-default feature gate, adult/non-crisis eligibility, short-lived one-use result capabilities, consent disclosure, microphone controls, and localized English/Telugu voice UI.
- Added mocked tests for eligibility, consent, minimum model context, token use/deletion, crisis phrase bypass, and no transcript persistence.
- Removed Exotel/Twilio routes, phone-call UI, and their provider setup; retained a temporary purge utility only for legacy phone-flow data.
- Updated API, privacy, architecture, product, test, and operations documentation for browser voice limits and launch gates.
- The prior Azure prototype was not live-tested. Current Gemini provider settings and App Service deployment are also not verified.
- Replaced the Azure browser voice provider with Google Gemini speech recognition, turn-by-turn text generation, and speech synthesis. Added paid-tier, provider-terms, and adult-only deployment gates; Gemini voice remains disabled by default.
- Added transcript-only-on-provider, temporary upload cleanup, stateless interaction, localized consent/privacy disclosures, conservative safety classification, and text-only reply fallback if synthesis fails.
- No live Gemini calls were made; provider credentials, billing, speech quality, Telugu quality, and account handling remain unverified. The provider's under-18 terms restriction blocks use in the current shared youth-accessible deployment without written clearance or isolation.

## Existing application baseline

- Age-adaptive PHQ-9 and GDS-15 screening in English and Telugu.
- Rule-based safety scan, risk/trend logic, progress history and delete action.
- Optional 14-day reminder email flow.
- Scripted browser support/read-aloud and disabled-by-default AI browser voice prototype.

Version tags and dated application releases have not yet been established.
