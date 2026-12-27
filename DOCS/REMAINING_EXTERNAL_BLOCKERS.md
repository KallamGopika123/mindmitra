# MindMitra — Remaining External Blockers

Everything implementable locally without external credentials, paid API calls, legal sign-off, or production hosting has been completed. The items below require external infrastructure, human review, or your explicit approval:

1. **Authorized Live OpenAI Realtime Smoke Test (English & Telugu)**
   - **Why blocked:** No unapproved billable API calls are permitted.
   - **Required:** Confirm `gpt-realtime-2.1` and `gpt-4o-mini-transcribe` project access, set a spend cap, rotate `OPENAI_API_KEY` if ever shared externally, flip approval gates (`MINDMITRA_WEB_VOICE_ENABLED=1`, `MINDMITRA_OPENAI_TERMS_APPROVED=1`, `MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT=1`), configure a real age-assurance verifier, and run a user-initiated synthetic voice test.

2. **Real Upstream Age-Assurance / Identity Gateway**
   - **Why blocked:** `SignedAssertionAgeVerifier` (`modules/age_assurance.py`) is implemented and tested, but connecting an actual KYC/age-verification provider or institutional IdP requires vendor credentials, contracts, and privacy approval.

3. **Production Hosting, HTTPS, Redis & Off-Host Backup Infrastructure**
   - **Why blocked:** No deployment authorized.
   - **Required:** Provision HTTPS hosting + Gunicorn, managed Redis (`MINDMITRA_REDIS_URL`, `MINDMITRA_REQUIRE_REDIS=1`), secret manager (Azure Key Vault / equivalent), scheduled daily `scripts/backup_db.py --encrypt` with `MINDMITRA_BACKUP_KEY` and encrypted off-host destination (`MINDMITRA_BACKUP_OFFHOST_DIR`), and alerting webhook (`MINDMITRA_ALERT_WEBHOOK_URL`).

4. **Real SMTP Email Delivery**
   - **Why blocked:** Sending real emails is disabled without configured credentials and explicit approval.
   - **Required:** Set `MINDMITRA_MAIL_MODE=smtp`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, and `APP_URL`.

5. **Clinical, Language, Legal & Compliance Sign-Off**
   - Qualified counselor/psychologist review of PHQ-9/GDS-15 cut-offs, plain-English wording, Telugu translations, and `modules/safety.py` crisis phrase lists.
   - Licensing/replacement of teen PHQ-9 items with official PHQ-A wording.
   - Re-verification of Tele-MANAS (`14416` / `1800-89-14416`) and `112` helpline text.
   - Legal/privacy approval against OpenAI Usage Policies and Under-18 API guidance.

6. **Approval to Delete Legacy Gemini Files & Packages**
   - See exact safe-removal inventory in [`docs/FINAL_END_TO_END_COMPLETION_REPORT.md`](FINAL_END_TO_END_COMPLETION_REPORT.md).

7. **Git Commit / Push / PR**
   - All changes remain uncommitted on branch `feature/openai-realtime-voice` awaiting your explicit instruction.
