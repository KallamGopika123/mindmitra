"""Opt-in email reminders with retries, deduplication, and decoupled delivery status tracking.

Privacy by design:
- The ``reminders`` table holds ONLY ``token``, ``email``, ``lang``, and ``due_ts``.
  It has NO user id and NO answers, so an email address cannot be linked to anyone's results.
- Delivery attempts/status are tracked in a separate ``reminder_delivery_status`` table keyed
  only by SHA-256(token) — storing no email address, no user id, and no health information.
- The email itself contains no health information. Each reminder is sent once and then deleted.
"""
import hashlib
import os
import re
import secrets
import smtplib
import sqlite3
import time
from email.message import EmailMessage

REMINDER_DAYS = 14
DEFAULT_MAX_RETRIES = 3
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    return isinstance(email, str) and len(email.strip()) <= 254 and EMAIL_RE.match(email.strip()) is not None


def _digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _connect(path):
    con = sqlite3.connect(path, timeout=10)
    con.execute(
        "CREATE TABLE IF NOT EXISTS reminders(token TEXT PRIMARY KEY, email TEXT UNIQUE, lang TEXT, due_ts REAL)"
    )
    return con


def _ensure_status_table(con):
    con.execute(
        """CREATE TABLE IF NOT EXISTS reminder_delivery_status (
            token_hash TEXT PRIMARY KEY,
            attempts INTEGER NOT NULL,
            last_attempt_ts REAL NOT NULL,
            last_status TEXT NOT NULL,
            last_error_code TEXT
        )"""
    )


def _record_status(path, token, status, attempts, error_code=None):
    con = _connect(path)
    try:
        _ensure_status_table(con)
        con.execute(
            """INSERT INTO reminder_delivery_status(token_hash, attempts, last_attempt_ts, last_status, last_error_code)
               VALUES(?,?,?,?,?)
               ON CONFLICT(token_hash) DO UPDATE SET
                 attempts=excluded.attempts,
                 last_attempt_ts=excluded.last_attempt_ts,
                 last_status=excluded.last_status,
                 last_error_code=excluded.last_error_code""",
            (_digest(token), attempts, time.time(), status, error_code),
        )
        con.commit()
    finally:
        con.close()


def delivery_status(path, token):
    """Return status metadata for a token without exposing any email address."""
    con = _connect(path)
    try:
        _ensure_status_table(con)
        row = con.execute(
            "SELECT attempts, last_attempt_ts, last_status, last_error_code FROM reminder_delivery_status WHERE token_hash=?",
            (_digest(token),),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return None
    return {
        "attempts": row[0],
        "last_attempt_ts": row[1],
        "last_status": row[2],
        "last_error_code": row[3],
    }


def add(path, email, lang, now=None, days=REMINDER_DAYS):
    """Save one pending reminder per email (a new request replaces the old one). Returns the unsubscribe token."""
    now = time.time() if now is None else now
    token = secrets.token_urlsafe(16)
    con = _connect(path)
    con.execute(
        "INSERT INTO reminders VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET "
        "token=excluded.token, lang=excluded.lang, due_ts=excluded.due_ts",
        (token, email.strip().lower(), lang, now + days * 86400),
    )
    con.commit()
    con.close()
    return token


def remove(path, token):
    con = _connect(path)
    n = con.execute("DELETE FROM reminders WHERE token=?", (token,)).rowcount
    con.commit()
    con.close()
    return n > 0


def due(path, now=None):
    now = time.time() if now is None else now
    con = _connect(path)
    rows = con.execute("SELECT token, email, lang FROM reminders WHERE due_ts <= ? ORDER BY due_ts", (now,)).fetchall()
    con.close()
    return rows


def build_message(texts, email, token, lang, app_url, sender):
    link = app_url.rstrip("/")
    unsubscribe = f"{link}/api/unsubscribe?token={token}&lang={lang}"
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = texts["email"]["subject"], sender, email
    msg.set_content(texts["email"]["body"].format(link=link, unsubscribe=unsubscribe))
    return msg


# ---------- senders: "console" writes a text file (safe for testing), "smtp" sends a real email ----------
def console_sender(outbox):
    def send(msg):
        os.makedirs(outbox, exist_ok=True)
        name = f"{int(time.time() * 1000)}-{secrets.token_hex(2)}.txt"
        with open(os.path.join(outbox, name), "w", encoding="utf-8") as f:
            f.write(f"To: {msg['To']}\nFrom: {msg['From']}\nSubject: {msg['Subject']}\n\n{msg.get_content()}")
    return send


def smtp_sender(env=None):
    env = os.environ if env is None else env
    host = env.get("SMTP_HOST", "").strip()
    if not host:
        raise RuntimeError("Set SMTP_HOST (and SMTP_PORT, SMTP_USER, SMTP_PASSWORD) to send real emails.")
    port = int(env.get("SMTP_PORT", 587))
    timeout = int(env.get("SMTP_TIMEOUT", 20))
    use_ssl = env.get("SMTP_USE_SSL", "0") == "1"

    def send(msg):
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=timeout) as server:
                if env.get("SMTP_USER"):
                    server.login(env["SMTP_USER"], env.get("SMTP_PASSWORD", ""))
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as server:
                server.starttls()
                if env.get("SMTP_USER"):
                    server.login(env["SMTP_USER"], env.get("SMTP_PASSWORD", ""))
                server.send_message(msg)
    return send


def make_sender(mode, outbox):
    return smtp_sender() if mode == "smtp" else console_sender(outbox)


def send_due(path, send, tr, app_url, sender, now=None, max_retries=DEFAULT_MAX_RETRIES, backoff_seconds=0.0):
    """Send every due reminder once with bounded retries and decoupled status tracking.

    A sent reminder is deleted immediately (preventing duplicates).
    A failed reminder stays pending for the next run and records only its error class name.
    """
    result = {"sent": 0, "failed": 0}
    seen_tokens = set()
    for token, email, lang in due(path, now):
        if token in seen_tokens:
            continue
        seen_tokens.add(token)
        msg = build_message(tr(lang), email, token, lang, app_url, sender)
        sent_ok = False
        last_err = None
        attempts = 0
        for attempt in range(1, max(1, max_retries) + 1):
            attempts = attempt
            try:
                send(msg)
                sent_ok = True
                break
            except Exception as exc:
                last_err = type(exc).__name__
                if attempt < max_retries and backoff_seconds > 0:
                    time.sleep(backoff_seconds * (2 ** (attempt - 1)))
        if sent_ok:
            if remove(path, token):
                _record_status(path, token, "sent", attempts)
                result["sent"] += 1
        else:
            status = "exhausted" if attempts >= max_retries else "failed"
            _record_status(path, token, status, attempts, error_code=last_err)
            result["failed"] += 1
    return result
