"""Send all reminders that are due. Run once a day (Windows Task Scheduler, cron, or a Render cron job).

  python send_reminders.py                      -> writes emails to the outbox folder (safe test mode)
  python send_reminders.py --pretend-days 14    -> act as if 14 days have passed, to test without waiting
  set MINDMITRA_MAIL_MODE=smtp  (plus SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, MAIL_FROM, APP_URL)
                                                -> send real emails
"""
import argparse
import os
import time

import app as mm
from modules import reminders


def main(argv=None):
    p = argparse.ArgumentParser(description="Send due reminder emails")
    p.add_argument("--pretend-days", type=float, default=0, help="act as if this many days have passed (for testing)")
    a = p.parse_args(argv)
    mode = os.environ.get("MINDMITRA_MAIL_MODE", "console")
    outbox = os.environ.get("MINDMITRA_OUTBOX", os.path.join(mm.BASE, "outbox"))
    res = reminders.send_due(
        mm.DB, reminders.make_sender(mode, outbox), mm.tr,
        app_url=os.environ.get("APP_URL", "http://127.0.0.1:5000"),
        sender=os.environ.get("MAIL_FROM", "MindMitra <no-reply@localhost>"),
        now=time.time() + a.pretend_days * 86400)
    print(f"Reminders sent: {res['sent']}, failed: {res['failed']} (mode: {mode})")
    return res


if __name__ == "__main__":
    main()
