# Security Audit Report

**Status:** Independent source review completed; several high-severity launch blockers remain  
**Review date:** 2026-12-08  
**This is not a penetration test, legal opinion, or compliance certification.**

## Scope and evidence

Reviewed the application, voice/security gates, Gemini service layer, browser flow, tests, and deployment/privacy documentation. The latest full automated suite reported 232 passed and 1 opt-in live test skipped. Phase 1 follow-up changes add bounded provider retries and safe status logging; this does not change the prior review's launch-blocker conclusions or constitute a new penetration test.

## Findings

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟠 HIGH | [safety.py](../../modules/safety.py), [voice_chat.py](../../modules/voice_chat.py), [gemini_services.py](../../modules/gemini_services.py) | 113–140; 426–430; 131–159 | Transcript override detection is pattern-based and cannot reliably neutralize arbitrary prompt injection; phrase scanning and an LLM classifier are not validated crisis detection. Common bypass phrases are tested, but arbitrary variants/model behavior remain unverified. | 9/10 |
| 2 | 🟠 HIGH | [app.py](../../app.py), [voice_chat.py](../../modules/voice_chat.py) | 53–61; 256–305; 338–345; 163–234 | No trusted age-assurance provider or authenticated identity/session ownership is configured. Browser-supplied UIDs are not authenticated identities. Voice issuance fails closed without the verifier, but history/deletion need a production authorization design. | 10/10 |
| 3 | 🟡 MEDIUM | [gemini_services.py](../../modules/gemini_services.py) | 27–48; 160–199 | Real requests returned 503/504 without a generated response; the user's latest 2026-12-08 19:00 IST run reproduced 503. Account access, speech quality, quota handling, and provider retention remain unverified. Reply calls use `models.generate_content` without an explicit `store=false` setting. | 9/10 |
| 4 | 🟡 MEDIUM | [app.py](../../app.py), [deployment runbook](../07-operations/DEPLOYMENT_OPERATIONS_RUNBOOK.md) | 18; 375–428; 84–91 | No deployed WSS ingress rate/connection controls, proxy/APM redaction, monitored incident response, or restore test has been evidenced. | 9/10 |

### Non-code launch blockers

Written provider approval for this consumer mental-health use and institutional/privacy review are not evidenced. Keep Gemini voice disabled unless the exact use is confirmed permitted or an appropriate provider is selected.

No confirmed critical exploitable vulnerability was established in the latest independent review. The high findings are launch blockers even without a demonstrated live model bypass.

## Existing safeguards

- Voice is disabled by default and unavailable in public-demo mode.
- Voice token issuance requires an installed age-verifier extension; user-entered age is not treated as verified by the server.
- Result tokens are hashed, short-lived, and single-use; consent is recorded before use.
- Consent and WebSocket endpoints enforce an exact origin allowlist.
- Crisis results and ineligible result levels are excluded from ordinary voice sessions.
- Request bodies and per-turn audio/session lengths are bounded.
- Provider credentials are server-side; code avoids logging transcript content.

These controls do not replace authentication, genuine age assurance, validated crisis triage, provider approval, or deployment controls.

## Required before pilot

1. Add and independently test a genuine age-assurance provider and authenticated session ownership.
2. Review authorization of history/delete APIs and bind data access to authenticated accounts.
3. Keep the voice feature off until safety controls and crisis workflow are reviewed by qualified professionals.
4. Obtain provider and institutional approval for the exact data/use case; verify current data retention.
5. Configure HTTPS/WSS, ingress limits, log redaction, database protection, retention/deletion, monitoring, and incident response.
6. Rotate the key that was disclosed in the chat workflow before any provider use. No credential value is included in this report.
