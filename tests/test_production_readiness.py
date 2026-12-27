"""Production-readiness tests: age assurance, consent revocation, headers, model allowlist, DB backup."""

import base64
import json
import sqlite3
import time

import pytest

import app
from modules import age_assurance, voice_chat
from scripts import backup_db

TEST_SECRET = "a-very-long-test-only-signing-secret-1234567890"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB", str(tmp_path / "prod.db"))
    voice_chat.rate_limiter.reset()
    voice_chat.monitor_registry.clear()
    yield app.app.test_client()
    voice_chat.rate_limiter.reset()
    voice_chat.monitor_registry.clear()


def _valid_claims(**overrides):
    now = int(time.time())
    base = {
        "sub": "verified-adult-1",
        "iss": "https://idp.example",
        "verified_adult": True,
        "iat": now - 5,
        "exp": now + 300,
    }
    base.update(overrides)
    return base


# ---------------- age assurance ----------------

def test_null_age_assurance_always_fails_closed():
    verifier = age_assurance.NullAgeAssuranceProvider()
    assert verifier(object()) is False


def test_signed_age_verifier_rejects_short_secret():
    with pytest.raises(ValueError, match="32"):
        age_assurance.SignedAssertionAgeVerifier("too-short")


def test_signed_age_verifier_accepts_valid_assertion():
    verifier = age_assurance.SignedAssertionAgeVerifier(TEST_SECRET, issuer="https://idp.example")
    token = age_assurance.sign_age_assertion(_valid_claims(), TEST_SECRET)
    assert verifier.verify_token(token) is True


@pytest.mark.parametrize("bad_token", [
    "",
    "not-a-token",
    "a.b.c",
    "!!!.???",
    "eyJ0ZXN0IjoxfQ.wrongsig",
])
def test_signed_age_verifier_rejects_malformed_or_bad_signature(bad_token):
    verifier = age_assurance.SignedAssertionAgeVerifier(TEST_SECRET)
    assert verifier.verify_token(bad_token) is False


def test_signed_age_verifier_rejects_expired_future_minor_and_wrong_issuer():
    verifier = age_assurance.SignedAssertionAgeVerifier(TEST_SECRET, issuer="https://idp.example", max_ttl_seconds=600)
    now = int(time.time())

    # Expired
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(iat=now - 500, exp=now - 10), TEST_SECRET))
    # Future iat
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(iat=now + 120, exp=now + 400), TEST_SECRET))
    # TTL exceeds max
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(iat=now, exp=now + 3600), TEST_SECRET))
    # Minor / false flag
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(verified_adult=False), TEST_SECRET))
    # Missing sub
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(sub="  "), TEST_SECRET))
    # Wrong issuer
    assert not verifier.verify_token(age_assurance.sign_age_assertion(_valid_claims(iss="https://evil.example"), TEST_SECRET))
    # Tampered payload with valid old signature format
    good = age_assurance.sign_age_assertion(_valid_claims(verified_adult=False), TEST_SECRET)
    _, sig = good.split(".")
    forged_body = base64.urlsafe_b64encode(json.dumps(_valid_claims(verified_adult=True)).encode()).rstrip(b"=").decode()
    assert not verifier.verify_token(f"{forged_body}.{sig}")


def test_env_age_verifier_fails_closed_when_unconfigured(monkeypatch):
    monkeypatch.delenv("MINDMITRA_AGE_ASSURANCE_PROVIDER", raising=False)
    monkeypatch.delenv("MINDMITRA_AGE_ASSURANCE_SECRET", raising=False)
    assert age_assurance.build_age_assurance_verifier_from_env() is None

    monkeypatch.setenv("MINDMITRA_AGE_ASSURANCE_PROVIDER", "signed_assertion")
    monkeypatch.setenv("MINDMITRA_AGE_ASSURANCE_SECRET", "short")
    assert age_assurance.build_age_assurance_verifier_from_env() is None

    monkeypatch.setenv("MINDMITRA_AGE_ASSURANCE_SECRET", TEST_SECRET)
    verifier = age_assurance.build_age_assurance_verifier_from_env()
    assert isinstance(verifier, age_assurance.SignedAssertionAgeVerifier)


def test_assess_uses_signed_assertion_verifier_end_to_end(client, monkeypatch):
    monkeypatch.setattr(voice_chat, "is_available", lambda: True)
    verifier = age_assurance.SignedAssertionAgeVerifier(TEST_SECRET, issuer="https://idp.example")
    monkeypatch.setitem(app.app.extensions, "mindmitra_age_assurance_verifier", verifier)
    body = {"uid": "u1", "age": 25, "answers": [2, 2, 2, 2, 2, 0, 0, 0, 0], "context": {}, "lang": "en"}

    # Without header -> denied
    assert client.post("/api/assess", json=body).get_json()["voice_token"] is None
    # With invalid header -> denied
    assert client.post("/api/assess", json=body, headers={"X-MindMitra-Age-Assertion": "bad.sig"}).get_json()["voice_token"] is None
    # With valid signed adult assertion -> allowed
    token = age_assurance.sign_age_assertion(_valid_claims(), TEST_SECRET)
    assert client.post("/api/assess", json=body, headers={"X-MindMitra-Age-Assertion": token}).get_json()["voice_token"]


# ---------------- consent revocation ----------------

def test_voice_consent_can_be_revoked_and_invalidates_token(client, monkeypatch):
    monkeypatch.setenv("MINDMITRA_WEB_VOICE_ENABLED", "1")
    monkeypatch.setenv("MINDMITRA_PUBLIC_DEMO", "0")
    monkeypatch.setenv("MINDMITRA_OPENAI_TERMS_APPROVED", "1")
    monkeypatch.setenv("MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT", "1")
    monkeypatch.setenv("MINDMITRA_ALLOWED_ORIGINS", "http://localhost")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fake-key-for-revocation-0001")

    token = voice_chat.issue_result_token(app.DB, "browser-id", "adult", 10, 2, False, "en")
    headers = {"Origin": "http://localhost"}

    assert client.post("/api/voice-consent", json={"token": token, "consent": True}, headers=headers).status_code == 200
    assert voice_chat.has_result_consent(app.DB, token) is True

    # Cross-origin revoke denied
    assert client.post("/api/voice-consent/revoke", json={"token": token}, headers={"Origin": "https://evil.example"}).status_code == 403
    # Same-origin revoke deletes token + consent immediately
    rev = client.post("/api/voice-consent/revoke", json={"token": token}, headers=headers)
    assert rev.status_code == 200 and rev.get_json() == {"ok": True, "revoked": True}
    assert voice_chat.has_result_consent(app.DB, token) is False
    assert voice_chat.consume_result_token(app.DB, token) is None


# ---------------- Realtime model allowlist ----------------

def test_realtime_model_allowlist_blocks_unapproved_models(monkeypatch):
    monkeypatch.setenv("MINDMITRA_WEB_VOICE_ENABLED", "1")
    monkeypatch.setenv("MINDMITRA_PUBLIC_DEMO", "0")
    monkeypatch.setenv("MINDMITRA_OPENAI_TERMS_APPROVED", "1")
    monkeypatch.setenv("MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT", "1")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-fake-key-for-allowlist-0001")
    monkeypatch.setenv("OPENAI_REALTIME_MODEL", "unapproved-experimental-model")

    with pytest.raises(voice_chat.VoiceConfigurationError, match="allowlist"):
        voice_chat.configuration()


# ---------------- security headers, cookies, prod validation ----------------

def test_security_headers_and_cookie_defaults(client):
    res = client.get("/")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert res.headers.get("Referrer-Policy") == "no-referrer"
    assert "microphone=(self)" in res.headers.get("Permissions-Policy", "")
    csp = res.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "https://api.openai.com" in csp
    assert "object-src 'none'" in csp
    assert app.app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.app.config["SESSION_COOKIE_SAMESITE"] == "Lax"

    assess_res = client.post("/api/assess", json={"uid": "h", "age": 25, "answers": [0] * 9, "context": {}})
    assert assess_res.headers.get("Cache-Control") == "no-store"


def test_validate_production_config_flags_insecure_voice_settings(monkeypatch):
    monkeypatch.setenv("MINDMITRA_WEB_VOICE_ENABLED", "1")
    monkeypatch.setenv("MINDMITRA_ALLOWED_ORIGINS", "http://mindmitra.example")
    monkeypatch.delitem(app.app.extensions, "mindmitra_age_assurance_verifier", raising=False)

    issues = app.validate_production_config()
    assert any("https://" in msg for msg in issues)
    assert any("age-assurance" in msg for msg in issues)


# ---------------- SQLite online backup ----------------

def test_sqlite_online_backup_creates_verified_copy(tmp_path):
    src = tmp_path / "source.db"
    dst = tmp_path / "backups" / "copy.db"
    con = sqlite3.connect(src)
    con.execute("CREATE TABLE results(uid TEXT, score INT)")
    con.execute("INSERT INTO results VALUES('u1', 7)")
    con.commit()
    con.close()

    backup_db.backup_sqlite(src, dst)
    assert dst.exists()
    check = sqlite3.connect(dst)
    assert check.execute("SELECT score FROM results WHERE uid='u1'").fetchone() == (7,)
    assert check.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    check.close()
