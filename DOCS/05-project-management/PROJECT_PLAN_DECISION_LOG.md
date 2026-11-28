# MindMitra Project Plan and Decision Log

**Status:** Draft; owners and dates are not assigned | **Last updated:** 2026-11-28 | **Project owner:** TBD

## 1. Work plan

| Phase | Deliverable | Exit condition | Owner/status |
|---|---|---|---|
| P0: Baseline documentation | PRD, MVP, SRS, architecture, risk, API, test, contribution, runbook, user guide, changelog | Documents match current source and open issues are visible | Project owner TBD |
| P1: Product/safety review | Review questions, scoring, safety wording, Telugu, target users, age scope | Named qualified reviewers record approval/changes | Not started |
| P2: Voice-agent definition | Platform-neutral prompt, boundaries, test/evaluation set | Product owner and reviewers approve behavior before provider configuration | In progress / draft |
| P3: Platform/provider decision | Choose web/Android/both, provider/model, session contract, data policy | Decision record approved; provider terms and retention understood | On hold |
| P4: Voice technical implementation | Consent/session lifecycle, short-lived credentials, controls, observability | Security/privacy review and tests pass | Blocked on P3 |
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
| D-004 | **Proposed:** voice agent is a separate MindMitra profile, not a modification of SafetyCall | Separate purpose, permissions, and safety configuration. | Confirm provider and profile ownership later. |
| D-005 | **Open/on hold:** final client platform | Existing repository is web-based; Android source referenced in earlier blueprint is not present here. | Product owner chooses web, Android project, or both. |
| D-006 | **Proposed:** first voice version has no tools, transcripts, outbound calls, or score/answer sharing | Minimizes scope and sensitive data while agent behavior is evaluated. | Review provider data handling and consent before any pilot. |
| D-007 | **Proposed:** do not auto-start voice on a score or detected phrase | Consent and crisis controls remain user-driven. | Confirm final crisis-state experience with reviewers. |
| D-008 | **Open:** voice model/provider, regions, target age group, hosting, auth, retention | These affect architecture, cost, safety, privacy, and operations. | Resolve before integration work. |

## 4. Change control

Record a new decision when an assumption changes. Each entry should include date, decision owner, alternatives considered, rationale, risks, and affected docs/code. Keep superseded entries for traceability rather than silently rewriting history.
