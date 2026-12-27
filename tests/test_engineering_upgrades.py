"""Comprehensive tests for Redis shared state, auth ownership, encrypted backups, observability, and SMTP reminders."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
import os
import sqlite3
import time

import pytest

import app
from modules import auth, observability, openai_realtime, reminders, shared_state, voice_chat
from scripts import backup_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB", str(tmp_path / "eng.db"))
    monkeypatch.delenv("MINDMITRA_AUTH_REQUIRED", raising=False)
    voice_chat.rate_limiter.reset()
    voice_chat.monitor_registry.clear()
    yield app.app.test_client()
    voice_chat.rate_limiter.reset()
    voice_chat.monitor_registry.clear()


# ---------------- 1. Redis shared-state & concurrency ----------------

class FakeRedis:
    """Minimal thread-safe Redis stand-in for testing RedisRateLimiter & RedisMonitorStore."""

    def __init__(self, fail=False):
        self.fail = fail
        self.zsets = {}
        self.kv = {}

    def ping(self):
        if self.fail:
            raise ConnectionError("redis down")
        return True

    def pipeline(self, transaction=True):
        return FakePipeline(self)

    def zrem(self, key, member):
        if self.fail:
            raise ConnectionError("redis down")
        if key in self.zsets:
            self.zsets[key].pop(member, None)

    def setex(self, key, ttl, value):
        if self.fail:
            raise ConnectionError("redis down")
        self.kv[key] = value

    def get(self, key):
        if self.fail:
            raise ConnectionError("redis down")
        return self.kv.get(key)

    def delete(self, key):
        if self.fail:
            raise ConnectionError("redis down")
        self.kv.pop(key, None)


class FakePipeline:
    def __init__(self, redis):
        self._r = redis
        self._ops = []

    def zremrangebyscore(self, k, mn, mx):
        self._ops.append(("zremrangebyscore", k, mn, mx))

    def zcard(self, k):
        self._ops.append(("zcard", k))

    def zadd(self, k, mapping):
        self._ops.append(("zadd", k, mapping))

    def pexpire(self, k, ms):
        self._ops.append(("pexpire", k, ms))

    def execute(self):
        if self._r.fail:
            raise ConnectionError("redis down")
        out = []
        for op in self._ops:
            kind = op[0]
            if kind == "zremrangebyscore":
                _, k, mn, mx = op
                z = self._r.zsets.setdefault(k, {})
                removed = [m for m, s in z.items() if mn <= s <= mx]
                for m in removed:
                    z.pop(m, None)
                out.append(len(removed))
            elif kind == "zcard":
                out.append(len(self._r.zsets.get(op[1], {})))
            elif kind == "zadd":
                self._r.zsets.setdefault(op[1], {}).update(op[2])
                out.append(len(op[2]))
            elif kind == "pexpire":
                out.append(True)
        return out


def test_redis_rate_limiter_enforces_limit_and_fails_closed():
    fake = FakeRedis()
    rl = shared_state.RedisRateLimiter(fake, window_seconds=60.0)
    assert rl.allow("ip:1", 2) is True
    assert rl.allow("ip:1", 2) is True
    assert rl.allow("ip:1", 2) is False
    assert rl.ping() is True

    fake.fail = True
    assert rl.allow("ip:1", 10) is False  # fail closed on Redis outage
    assert rl.ping() is False


def test_in_memory_rate_limiter_handles_concurrent_requests():
    rl = shared_state.InMemoryRateLimiter(window_seconds=60.0)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: rl.allow("shared-ip", 5), range(20)))
    assert sum(results) == 5


def test_multi_worker_monitor_registry_shares_state_via_store():
    shared = shared_state.RedisMonitorStore(FakeRedis())
    worker_a = openai_realtime.SessionMonitorRegistry(store=shared)
    worker_b = openai_realtime.SessionMonitorRegistry(store=shared)

    sid, nonce = worker_a.create("en", 60, 8, "Call 14416 or 112.")
    # Worker B (no local memory) can still verify nonce and detect crisis!
    snap = worker_b.check_transcript(sid, nonce, "I want to kill myself.", role="user")
    assert snap["status"] == "crisis_stopped"
    assert snap["crisis"] is True
    # Wrong nonce still rejected across workers
    assert worker_b.get(sid, "bad-nonce-0000000000") is None
    # Stop removes shared record
    worker_b.stop(sid, nonce)
    assert worker_a._store.load(sid) is None


def test_require_redis_fails_closed_when_url_unset(monkeypatch):
    monkeypatch.delenv("MINDMITRA_REDIS_URL", raising=False)
    monkeypatch.setenv("MINDMITRA_REQUIRE_REDIS", "1")
    rl, _ = shared_state.build_shared_backends_from_env()
    assert isinstance(rl, shared_state.UnavailableRateLimiter)
    assert rl.allow("ip:1", 10) is False
    assert rl.ping() is False


# ---------------- 2. Authentication & user ownership ----------------

def test_auth_register_login_me_logout_and_ownership_isolation(client, monkeypatch):
    monkeypatch.setenv("MINDMITRA_AUTH_REQUIRED", "1")
    # Unauthenticated access rejected
    assert client.post("/api/history", json={"uid": "spoof"}).status_code == 401
    assert client.post("/api/delete", json={"uid": "spoof"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Weak password rejected
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": "short"}).status_code == 400

    # Register user A
    ra = client.post("/api/auth/register", json={"email": "a@example.com", "password": "strong-password-123"})
    assert ra.status_code == 201
    uid_a = ra.get_json()["user_id"]
    assert client.get("/api/auth/me").get_json()["user_id"] == uid_a

    # Duplicate register rejected
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": "strong-password-123"}).status_code == 409

    # Assess with spoofed uid -> server binds strictly to uid_a
    assert client.post("/api/assess", json={"uid": "other-user", "age": 25, "answers": [1] * 9, "context": {}}).status_code == 200
    assert len(client.post("/api/history", json={"uid": "other-user"}).get_json()["checkins"]) == 1

    # Logout destroys server session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # Register user B -> cannot read or delete user A's scores even if spoofing uid_a!
    rb = client.post("/api/auth/register", json={"email": "b@example.com", "password": "another-strong-password"})
    assert rb.status_code == 201
    assert client.post("/api/history", json={"uid": uid_a}).get_json()["checkins"] == []
    assert client.post("/api/delete", json={"uid": uid_a}).get_json()["deleted"] == 0

    # Login user A again -> A's score is still intact!
    assert client.post("/api/auth/logout").status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "strong-password-123"}).status_code == 200
    assert len(client.post("/api/history", json={}).get_json()["checkins"]) == 1


def test_expired_auth_session_is_rejected(tmp_path):
    db_path = str(tmp_path / "sess.db")
    uid, err = auth.register_user(db_path, "exp@example.com", "strong-password-999")
    assert err is None
    token, _ = auth.create_session(db_path, uid, ttl=1)
    assert auth.get_session_user(db_path, token) == uid
    con = sqlite3.connect(db_path)
    con.execute("UPDATE auth_sessions SET expires_at=0")
    con.commit()
    con.close()
    assert auth.get_session_user(db_path, token) is None


# ---------------- 3. Encrypted backup, restore & retention ----------------

def test_encrypted_backup_restore_offhost_and_retention(tmp_path):
    key = backup_db.generate_backup_key()
    src = tmp_path / "live.db"
    con = sqlite3.connect(src)
    con.execute("CREATE TABLE results(uid TEXT, score INT)")
    con.execute("INSERT INTO results VALUES('u1', 11)")
    con.commit()
    con.close()

    bdir = tmp_path / "backups"
    offhost = tmp_path / "offhost"
    enc_path = bdir / "live-1.db.enc"
    backup_db.backup_sqlite(src, enc_path, encrypt=True, encryption_key=key, offhost_dir=offhost)
    assert enc_path.exists()
    assert (offhost / "live-1.db.enc").exists()
    assert b"SQLite format 3" not in enc_path.read_bytes()  # truly encrypted

    # Wrong key must fail without overwriting target
    target = tmp_path / "restored.db"
    with pytest.raises(RuntimeError, match="decryption"):
        backup_db.restore_sqlite(enc_path, target, encryption_key=backup_db.generate_backup_key())
    assert not target.exists()

    # Correct key restores cleanly
    backup_db.restore_sqlite(enc_path, target, encryption_key=key)
    check = sqlite3.connect(target)
    assert check.execute("SELECT score FROM results WHERE uid='u1'").fetchone() == (11,)
    assert check.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    check.close()

    # Retention NEVER deletes the only valid backup even if old
    old_ts = time.time() - 90 * 86400
    os.utime(enc_path, (old_ts, old_ts))
    assert backup_db.apply_retention(bdir, keep_days=1, keep_count=1) == []
    assert enc_path.exists()

    # With 2 backups, older one beyond keep_count/keep_days IS pruned
    newer = bdir / "live-2.db.enc"
    backup_db.backup_sqlite(src, newer, encrypt=True, encryption_key=key)
    removed = backup_db.apply_retention(bdir, keep_days=1, keep_count=1)
    assert removed == [enc_path] and newer.exists()


# ---------------- 4. Observability redaction & alerts ----------------

def test_structured_formatter_redacts_secrets_and_emails():
    fmt = observability.JsonRedactingFormatter()
    raw = "key=sk-proj-abcdefghijklmnop123456 Bearer eyJhbGciOiJIUzI1NiJ9 email=user@example.com token=secret123"
    record = logging.LogRecord("mindmitra", logging.WARNING, __file__, 1, raw, (), None)
    rendered = fmt.format(record)
    parsed = json.loads(rendered)
    assert "sk-proj-" not in parsed["message"]
    assert "eyJhbGciOiJIUzI1NiJ9" not in parsed["message"]
    assert "user@example.com" not in parsed["message"]
    assert "secret123" not in parsed["message"]
    assert "[REDACTED_KEY]" in parsed["message"]
    assert "[REDACTED_EMAIL]" in parsed["message"]


def test_emit_alert_strips_sensitive_metadata(monkeypatch):
    monkeypatch.setenv("MINDMITRA_ALERT_WEBHOOK_URL", "https://alerts.example/hook")
    captured = []
    ok = observability.emit_alert(
        "readyz_failed",
        severity="error",
        metadata={"note": "private", "email": "x@y.com", "component": "redis"},
        post_fn=lambda url, payload: captured.append((url, payload)),
    )
    assert ok is True
    assert captured[0][1]["metadata"] == {"component": "redis"}


# ---------------- 6. SMTP reminders retry & decoupled status ----------------

def test_reminders_retry_and_track_status_without_exposing_email(tmp_path):
    db_path = str(tmp_path / "rem.db")
    tok = reminders.add(db_path, "user@example.com", "en", now=0)
    calls = {"n": 0}

    def flaky_once(msg):
        calls["n"] += 1
        if calls["n"] < 2:
            raise OSError("temporary smtp reset")

    res = reminders.send_due(
        db_path, flaky_once, app.tr, "http://127.0.0.1:5000", "MindMitra <no-reply@localhost>",
        now=20 * 86400, max_retries=3, backoff_seconds=0.0,
    )
    assert res == {"sent": 1, "failed": 0}
    assert calls["n"] == 2
    st = reminders.delivery_status(db_path, tok)
    assert st["last_status"] == "sent" and st["attempts"] == 2
    assert reminders.due(db_path, now=30 * 86400) == []

    # Permanently failing reminder records exhausted and stays queued
    tok2 = reminders.add(db_path, "fail@example.com", "en", now=0)
    res2 = reminders.send_due(
        db_path, lambda m: (_ for _ in ()).throw(TimeoutError("down")),
        app.tr, "http://127.0.0.1:5000", "MindMitra <no-reply@localhost>",
        now=20 * 86400, max_retries=2, backoff_seconds=0.0,
    )
    assert res2 == {"sent": 0, "failed": 1}
    st2 = reminders.delivery_status(db_path, tok2)
    assert st2["last_status"] == "exhausted" and st2["attempts"] == 2 and st2["last_error_code"] == "TimeoutError"
    cols = [c[1] for c in sqlite3.connect(db_path).execute("PRAGMA table_info(reminder_delivery_status)")]
    assert "email" not in cols and "uid" not in cols
