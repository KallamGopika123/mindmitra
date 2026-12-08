# MindMitra Project Plan and Decision Log

**Status:** Draft; owners and dates are not assigned | **Last updated:** 2026-12-06 | **Project owner:** TBD

## 1. Work plan

| Phase | Deliverable | Exit condition | Owner/status |
|---|---|---|---|
| P0: Baseline documentation | PRD, MVP, SRS, architecture, risk, API, test, contribution, runbook, user guide, changelog | Documents match current source and open issues are visible | Project owner TBD |
| P1: Product/safety review | Review questions, scoring, safety wording, Telugu, target users, age scope | Named qualified reviewers record approval/changes | User reports reviews ready; evidence/owners not recorded here |
| P2: Browser voice definition | Optional in-browser voice flow, adult eligibility, safety limits, privacy, and evaluation plan | Qualified reviewers approve the complete operating boundary | Flow drafted and coded; reviews/evidence not recorded here |
| P3: Platform/provider decision | Google Gemini paid-tier voice services and Azure Linux App Service hosting | Verify provider terms, under-18 restriction, data handling, costs, and speech quality | Provider settings not configured; terms block shared youth-accessible deployment without clearance/isolation |
| P4: Browser voice implementation | Consent and session lifecycle, microphone capture, transcription, constrained replies, controls | Code tests pass; private deployment and live provider checks pass | Disabled-by-default Gemini prototype implemented; automated checks/live validation pending |
| P5: Controlled evaluation | Usability, language, safety, reliability testing | Launch gates complete; issues triaged | Not started |
| P6: Release/operations | Deployment, monitoring, backups, rollback, incident contacts | Runbook verified in target environment | Azure App Service runbook added; target resource not connected |

No dates or committed launch milestones are set. Do not treat phase labels as delivery promises.

## 2. Roles and ownership

| Role | Owner |
|---|---|
| Product owner/project lead | TBD |
| Backend/frontend engineer | TBD |
| Qualified mental-health reviewer | TBD |
| Telugu language reviewer | TBD |
| Privacy/security reviewer | TBD |
| Deployment/on-call operator | TBD |

Assign named owners before any production pilot.

## 3. Decision log

| ID | Decision/status | Rationale | Follow-up |
|---|---|---|---|
| D-001 | **Current:** Flask + browser client + SQLite | Matches the source in this repository. | Revisit only through an approved architecture change. |
| D-002 | **Current:** English and Telugu | These are the current language files and UI options. | Keep schema parity and qualified language review. |
| D-003 | **Current:** screening is not diagnosis | Product limitation and safety boundary. | Keep disclaimers and avoid clinical efficacy claims. |
| D-004 | **Superseded:** MindMitra calling is a separate support capability and does not integrate with an external emergency-calling service | The approved v2 interaction is user-started browser audio, not a call. | Do not add a telephone/emergency-calling integration without a separate product decision. |
| D-005 | **Resolved:** retain the current web app for v2 | The intended voice interaction stays in the existing Flask/browser application; Android source is not present here. | Browser voice direction is recorded in D-016. |
| D-006 | **Superseded:** a user may request one outbound AI follow-up after screening; the backend initiates it, not the LLM | Historical phone-flow decision; the approved v2 direction is browser voice without telephone calls. | Do not restore without a separate product decision. |
| D-007 | **Proposed:** LLM is a bounded supportive layer; application policy owns screening, voice eligibility, and safety transitions | Prevents generated conversation from becoming diagnosis, risk scoring, or emergency dispatch. | Qualified mental-health and safety review required before a pilot. |
| D-008 | **Retired:** Twilio Programmable Voice + Conversation Relay and Gemini API for fictional role-play | This disconnected demo was removed after the product decision changed to user-started browser audio. | Do not restore without a separate product decision. |
| D-009 | **Superseded:** fictional-only demo boundary based on Gemini unpaid-service terms | It was replaced at the time by a distinct consented Azure browser flow; the later Gemini migration and terms gate are recorded in D-017. | Historical decision retained for traceability. |
| D-010 | **User-selected technical pilot boundary:** adults 18+ with eligible level-2, non-crisis results only | Excludes minors and urgent results from the initial implementation. | This code gate is not clinical approval; obtain safeguarding and qualified-reviewer approval before enabling. |
| D-011 | **Retired:** signed provider callbacks, keypad consent, fixed test recipient, and phone safety scan | These controls belonged to the removed telephone demo, not browser voice. | No phone callback path remains. |
| D-012 | **Superseded:** Exotel telephony/OTP plus Azure Speech and Azure-hosted chat | Exotel telephony and OTP were removed; the Azure provider choice was later replaced by D-017. | Historical decision retained for traceability. |
| D-013 | **Retired:** one immediate call attempt with no retry | No outbound-call request exists in the approved design. | N/A unless product scope changes. |
| D-014 | **Historical:** delete phone data at call completion/within 24 hours; retain coarse status up to 30 days | Applies only to legacy phone-flow data, not the browser voice session. | Run temporary purge until the legacy retention window has elapsed; preserve screening records. |
| D-015 | **User-selected host candidate:** Linux Azure App Service with WebSockets enabled | Supports the current Flask-Sock browser session. | Configure persistent storage, server settings, HTTPS, and threaded Gunicorn startup; verify live WSS behavior. |
| D-016 | **Superseded provider choice:** optional, user-started in-browser voice conversation about eligible results; no real or simulated outbound call; Azure Speech + Azure OpenAI | The browser-only product direction remains; the provider was migrated to Gemini by D-017. | Historical implementation decision retained for traceability. |
| D-017 | **User-approved provider migration:** replace Azure browser voice services with Google Gemini transcription, response generation, and speech synthesis; preserve the browser-only flow | Keeps the feature turn-based and in-app, with in-memory WAV packaging, temporary provider-file deletion, and stateless Interactions. | Feature stays off by default. Adult-only hosting addresses only the under-18 restriction; current Gemini terms also restrict consumer use and clinical/medical advice. Require Google's written confirmation that this exact use is permitted, or choose another provider. Paid-tier, safety, Telugu-language, privacy/security, and deployment reviews remain required. |

## 4. Change control

Record a new decision when an assumption changes. Each entry should include date, decision owner, alternatives considered, rationale, risks, and affected docs/code. Keep superseded entries for traceability rather than silently rewriting history.
