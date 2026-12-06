# MindMitra Project Plan and Decision Log

**Status:** Draft; owners and dates are not assigned | **Last updated:** 2026-12-06 | **Project owner:** TBD

## 1. Work plan

| Phase | Deliverable | Exit condition | Owner/status |
|---|---|---|---|
| P0: Baseline documentation | PRD, MVP, SRS, architecture, risk, API, test, contribution, runbook, user guide, changelog | Documents match current source and open issues are visible | Project owner TBD |
| P1: Product/safety review | Review questions, scoring, safety wording, Telugu, target users, age scope | Named qualified reviewers record approval/changes | Not started |
| P2: Voice follow-up definition | Opt-in outbound call flow, eligibility, emergency path, age scope, privacy, and evaluation plan | Product owner and qualified reviewers approve the full operating boundary | In progress / draft |
| P3: Platform/provider decision | Choose client, region, telephony/speech/LLM providers, contact verification, and data policy | Decision record approved; provider terms and local calling requirements understood | On hold; blocked on P2 |
| P4: Voice technical implementation | Consent and call-job lifecycle, asynchronous dialing, provider callbacks, constrained conversation, controls | P2/P3 decisions approved; privacy/security review and tests pass | Blocked on P2/P3 |
| P5: Controlled evaluation | Usability, language, safety, reliability testing | Launch gates complete; issues triaged | Not started |
| P6: Release/operations | Deployment, monitoring, backups, rollback, incident contacts | Runbook verified in target environment | Not started |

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
| D-004 | **Proposed:** MindMitra calling is a separate support capability and does not integrate with an external emergency-calling service | Keeps supportive follow-up distinct from emergency response. | Revisit only if a staffed human service and its responsibilities are approved. |
| D-005 | **Open/on hold:** final client platform | Existing repository is web-based; Android source referenced in earlier blueprint is not present here. | Product owner chooses web, Android project, or both. |
| D-006 | **Proposed:** a user may explicitly request an outbound AI follow-up after screening; the backend initiates it, not the LLM | Separates call initiation/consent from conversation generation and prevents score-triggered calls. | Define eligibility, number verification, provider, and call-job lifecycle before implementation. |
| D-007 | **Proposed:** LLM is a bounded supportive layer; deterministic application policy owns screening, call eligibility, and safety transitions | Prevents generated conversation from becoming diagnosis, risk scoring, or emergency dispatch. | Qualified mental-health and safety review required before a pilot. |
| D-008 | **Open:** emergency path, human coverage, age scope, client platform, provider/region, contact verification, authorization, and retention | These affect safety, privacy, law, cost, and operations. | Resolve before integration; emergency path is a launch blocker. |
| D-009 | **Proposed:** send only minimum, consented screening context; no optional note, full answer set, or model training on user conversation data | Supports relevance while limiting sensitive-data exposure. | Verify provider no-training, processing, logging, and deletion terms; define consent and retention. |
| D-010 | **Recommended, not approved:** initial calling pilot limited to adults and non-urgent follow-ups | Reduces safeguarding scope while emergency and minor-specific policies are unresolved. | Obtain product-owner and qualified-reviewer approval; do not treat as current eligibility policy. |

## 4. Change control

Record a new decision when an assumption changes. Each entry should include date, decision owner, alternatives considered, rationale, risks, and affected docs/code. Keep superseded entries for traceability rather than silently rewriting history.
