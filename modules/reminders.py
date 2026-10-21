"""Opt-in email reminders.

Privacy by design: the reminders table holds only an email, a language, a due date and a random token.
It has NO user id and NO answers, so an email address cannot be linked to anyone's results.
The email itself contains no health information. Each reminder is sent once and then deleted.
"""
import os
import re
import secrets
import smtplib
import sqlite3
import time
from email.message import EmailMessage

REMINDER_DAYS = 14
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def valid_email(email):
    return isinstance(email, str) and len(email.strip()) <= 254 and EMAIL_RE.match(email.strip()) is not None


def _connect(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS reminders(token TEXT PRIMARY KEY, email TEXT UNIQUE, lang TEXT, due_ts REAL)")
    return con


def add(path, email, lang, now=None, days=REMINDER_DAYS):
    """Save one pending reminder per email (a new request replaces the old one). Returns the unsubscribe token."""
    now = time.time() if now is None else now
    token = secrets.token_urlsafe(16)
    con = _connect(path)
    con.execute("INSERT INTO reminders VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET "
                "token=excluded.token, lang=excluded.lang, due_ts=excluded.due_ts",
                (token, email.strip().lower(), lang, now + days * 86400))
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
    host = env.get("SMTP_HOST")
    if not host:
        raise RuntimeError("Set SMTP_HOST (and SMTP_PORT, SMTP_USER, SMTP_PASSWORD) to send real emails.")

    def send(msg):
        with smtplib.SMTP(host, int(env.get("SMTP_PORT", 587)), timeout=20) as server:
            server.starttls()
            if env.get("SMTP_USER"):
                server.login(env["SMTP_USER"], env.get("SMTP_PASSWORD", ""))
            server.send_message(msg)
    return send


def make_sender(mode, outbox):
    return smtp_sender() if mode == "smtp" else console_sender(outbox)


def send_due(path, send, tr, app_url, sender, now=None):
    """Send every reminder that is due. A sent reminder is deleted. A failed one stays for the next run."""
    result = {"sent": 0, "failed": 0}
    for token, email, lang in due(path, now):
        try:
            send(build_message(tr(lang), email, token, lang, app_url, sender))
        except Exception:
            result["failed"] += 1
            continue
        remove(path, token)
        result["sent"] += 1
    return result
