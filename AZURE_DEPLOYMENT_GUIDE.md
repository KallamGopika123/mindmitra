# Azure App Service Deployment Preparation

**Status:** Preparation guide only; no Azure resource was provisioned or deployed  
**Target:** Linux Azure App Service, Python 3.12

## Do not deploy until

- Provider terms and intended-use approval are confirmed in writing, or an appropriate provider is chosen.
- Genuine age assurance, authenticated identity/session binding, and data access controls are implemented and reviewed.
- Privacy, retention, deletion, crisis workflow, accessibility, and English/Telugu safety are reviewed by qualified people.
- A restricted staging environment and rollback/incident owner exist.

Adult-only hosting and operator environment flags do not resolve consumer/medical-use restrictions or substitute for age verification.

## App Service preparation

1. Use a private Azure subscription/resource group and a real domain. Check Azure for Students eligibility before purchasing resources; account/credit availability was not checked from this workspace.
2. Create Linux App Service with Python 3.12 and deploy the repository root. Set `SCM_DO_BUILD_DURING_DEPLOYMENT=1`.
3. Install dependencies from `requirements.txt`. The non-Windows dependency marker includes Gunicorn.
4. Configure the startup command:

   ```text
   gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 --threads 8 app:app
   ```

5. Enable WebSockets and HTTPS Only. Confirm the deployment uses HTTPS for pages and WSS for `/api/voice-session`.
6. Set `MINDMITRA_ALLOWED_ORIGINS` to the exact canonical HTTPS origin(s); do not use wildcards.
7. Store `GEMINI_API_KEY` and any mail credentials in protected App Service settings or Key Vault references. Do not commit `.env` or paste secret values into deployment files.
8. Use persistent storage for SQLite (the runbook uses `/home/screening.db`) and one app instance only. Move to a shared database before scaling horizontally.
9. Keep voice and Gemini approval flags at `0` until all prerequisite evidence exists. Install the trusted verifier in server code; never treat an environment flag as age verification.
10. Configure WebSocket connection/message limits at ingress, rate limits, secure headers, log redaction, monitoring, backup/restore, retention, deletion, and incident response.

## Readiness probes and verification

- `/healthz` is a liveness response.
- `/readyz` checks SQLite readiness.
- Neither endpoint verifies Gemini, age assurance, approvals, ingress policy, or privacy configuration.

Before any pilot, deploy to a restricted staging URL and validate synthetic assessment flow, consent refusal, age-verification failure, origin rejection, WSS, rate limits, session ownership, deletion, restart recovery, and logs. Run the live Gemini test only after approvals and record actual results. Do not publish a public endpoint from this guide.

See [the operations runbook](DOCS/07-operations/DEPLOYMENT_OPERATIONS_RUNBOOK.md) for detailed operating procedures.
