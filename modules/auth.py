"""Optional server-side authentication and session ownership for MindMitra.

Design principles:
- Uses stdlib ``hashlib.scrypt`` with per-user random salt and constant-time comparison.
- Opaque session tokens are stored SHA-256-hashed in SQLite with explicit expiry.
- No fake authentication, no hardcoded credentials, no personal data logged.
- When ``MINDMITRA_AUTH_REQUIRED=1``, history/delete/assess ownership require a valid session
  and ignore any browser-supplied ``uid`` so users can never access or delete others' data.
- When ``MINDMITRA_AUTH_REQUIRED=0`` (default for local anonymous screening), anonymous mode
  continues to work, AND any logged-in session strictly binds data to the authenticated user.
"""

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time

SESSION_COOKIE_NAME = "mm_session"
DEFAULT_SESSION_TTL_SECONDS = 24 * 3600
MIN_PASSWORD_LENGTH = 10
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1


def auth_required():
    return os.environ.get("MINDMITRA_AUTH_REQUIRED", "0").strip() == "1"


def session_ttl_seconds():
    raw = os.environ.get("MINDMITRA_SESSION_TTL_SECONDS", str(DEFAULT_SESSION_TTL_SECONDS)).strip()
    try:
        val = int(raw)
    except ValueError:
        return DEFAULT_SESSION_TTL_SECONDS
    return max(300, min(val, 30 * 86400))


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = bytes.fromhex(parts[1])
        expected = bytes.fromhex(parts[2])
    except ValueError:
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def _connect(db_path):
    con = sqlite3.connect(db_path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute(
        """CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            email_hash TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at REAL NOT NULL
        )"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS auth_sessions (
            token_hash TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL
        )"""
    )
    con.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (time.time(),))
    con.commit()
    return con


def _email_digest(email):
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def register_user(db_path, email, password):
    """Create a new account storing only hashed email and scrypt password hash."""
    if not isinstance(email, str) or not EMAIL_RE.fullmatch(email.strip()) or len(email.strip()) > 254:
        return None, "invalid_email"
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        return None, "weak_password"
    user_id = f"usr_{secrets.token_urlsafe(16)}"
    email_hash = _email_digest(email)
    pw_hash = hash_password(password)
    con = _connect(db_path)
    try:
        try:
            con.execute(
                "INSERT INTO users(user_id, email_hash, password_hash, created_at) VALUES(?,?,?,?)",
                (user_id, email_hash, pw_hash, time.time()),
            )
            con.commit()
        except sqlite3.IntegrityError:
            return None, "account_exists"
        return user_id, None
    finally:
        con.close()


def authenticate_user(db_path, email, password):
    """Verify credentials and return ``user_id`` on success, else ``None``."""
    if not isinstance(email, str) or not isinstance(password, str):
        return None
    con = _connect(db_path)
    try:
        row = con.execute(
            "SELECT user_id, password_hash FROM users WHERE email_hash=?",
            (_email_digest(email),),
        ).fetchone()
    finally:
        con.close()
    if row is None or not verify_password(password, row["password_hash"]):
        return None
    return row["user_id"]


def create_session(db_path, user_id, ttl=None):
    """Mint an opaque session token, store only its SHA-256 hash, return (token, expires_at)."""
    token = secrets.token_urlsafe(32)
    now = time.time()
    expires_at = now + (session_ttl_seconds() if ttl is None else max(1, ttl))
    con = _connect(db_path)
    try:
        con.execute(
            "INSERT INTO auth_sessions(token_hash, user_id, created_at, expires_at) VALUES(?,?,?,?)",
            (_hash_token(token), user_id, now, expires_at),
        )
        con.commit()
    finally:
        con.close()
    return token, expires_at


def get_session_user(db_path, token):
    """Return authenticated ``user_id`` for a valid unexpired session token, else ``None``."""
    if not isinstance(token, str) or len(token) < 20:
        return None
    con = _connect(db_path)
    try:
        row = con.execute(
            "SELECT user_id, expires_at FROM auth_sessions WHERE token_hash=?",
            (_hash_token(token),),
        ).fetchone()
        if row is None or row["expires_at"] <= time.time():
            if row is not None:
                con.execute("DELETE FROM auth_sessions WHERE token_hash=?", (_hash_token(token),))
                con.commit()
            return None
        return row["user_id"]
    finally:
        con.close()


def destroy_session(db_path, token):
    if not isinstance(token, str) or not token:
        return False
    con = _connect(db_path)
    try:
        cur = con.execute("DELETE FROM auth_sessions WHERE token_hash=?", (_hash_token(token),))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()
