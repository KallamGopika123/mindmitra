"""Expire legacy Exotel follow-up contact data after the phone flow is retired."""

import os
import sqlite3
import time

PHONE_RETENTION_SECONDS = 24 * 60 * 60


def purge_expired(db_path):
    if not os.path.isfile(db_path):
        return
    con = sqlite3.connect(db_path, timeout=10)
    try:
        tables = {
            row[0]
            for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        now = time.time()
        if "followup_eligibility" in tables:
            con.execute(
                "DELETE FROM followup_eligibility WHERE created_at <= ?",
                (now - PHONE_RETENTION_SECONDS,),
            )
        if "followup_jobs" in tables:
            con.execute(
                """UPDATE followup_jobs
                   SET phone_cipher=NULL, phone_hash=NULL, ip_hash=NULL, otp_hash=NULL,
                       otp_expires=NULL
                   WHERE expires_at <= ?""",
                (now,),
            )
            con.execute("DELETE FROM followup_jobs WHERE status_expires_at <= ?", (now,))
        con.commit()
    finally:
        con.close()
