"""Opt-in, consent-gated browser voice sessions powered by the OpenAI Realtime API.

Architecture:
1. Screening, deterministic scoring, risk classification, and crisis checks remain in app.py.
2. Eligible adult (18+), verified, level-2, non-crisis results receive a short-lived capability token.
3. After explicit affirmative consent (recorded server-side), the browser requests a short-lived
   OpenAI Realtime ephemeral client secret from POST /api/voice/realtime-token.
4. The browser connects microphone/speaker audio directly to OpenAI Realtime over WebRTC.
5. The backend optionally/by-default attaches a server-side sideband WebSocket monitor that checks
   completed transcripts with deterministic safety rules and fails closed on errors or crisis signals.
"""

from modules.shared_state import (
    InMemoryRateLimiter,
    build_shared_backends_from_env,
)
import hashlib
import os
import re
import secrets
import sqlite3
import threading
import time

from modules.openai_realtime import (
    ALLOWED_VOICES,
    DEFAULT_ALLOWED_REALTIME_MODELS,
    DEFAULT_REALTIME_MODEL,
    DEFAULT_TRANSCRIPTION_MODEL,
    DEFAULT_VOICE_EN,
    DEFAULT_VOICE_TE,
    MODEL_ID_RE,
    PROVIDER_ID,
    REALTIME_CALLS_URL,
    OpenAIRealtimeError,
    OpenAIRealtimeProvider,
    SessionMonitorRegistry,
    VoiceProviderError,
    validate_api_key_format,
)

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
TOKEN_LIFETIME_SECONDS = 10 * 60
MAX_AUDIO_SECONDS = 30
VOICE_CONSENT_VERSION = "v2-openai-realtime"
MAX_TURNS = 8
MAX_SESSION_SECONDS = 10 * 60
DEFAULT_RATE_LIMIT_PER_MINUTE = 6
MAX_SCORE = {"adult": 27, "older": 15}
TRACK_NAME = {"adult": "PHQ-9", "older": "GDS-15"}
LANGUAGES = {"en", "te"}

SYSTEM_PROMPTS = {
    "en": (
        "You are MindMitra's supportive AI voice assistant discussing a person's screening result. "
        "Always identify yourself as an AI assistant. You are not a doctor, therapist, psychologist, "
        "or emergency service. Never diagnose a medical or mental-health condition, never prescribe "
        "medication, never give individualized medical treatment, never promise safety, and never "
        "recalculate or override the screening score or risk level. A screening score is not a "
        "diagnosis and cannot describe the whole person. Speak warmly in clear, plain English "
        "under 45 words per turn. Ask one gentle question at a time, offer small low-risk next "
        "steps, and encourage qualified human support when helpful. Never encourage or instruct "
        "self-harm. If the person expresses self-harm, suicide, or immediate danger, stop ordinary "
        "conversation immediately, encourage them to use the app's safety resources, and advise "
        "calling Tele-MANAS at 14416 or emergency services at 112 (in India) or reaching a trusted "
        "person right away."
    ),
    "te": (
        "మీరు MindMitra యొక్క సహాయక AI వాయిస్ అసిస్టెంట్. మీరు ఎల్లప్పుడూ AI అసిస్టెంట్‌గానే "
        "పరిచయం చేసుకోవాలి. మీరు డాక్టర్, థెరపిస్ట్, సైకాలజిస్ట్ లేదా అత్యవసర సేవ కాదు. "
        "వైద్య నిర్ధారణ చేయకండి, మందులు సూచించకండి, స్కోరు లేదా ప్రమాద స్థాయిని మార్చకండి, "
        "భద్రతకు హామీ ఇవ్వకండి. స్క్రీనింగ్ స్కోరు నిర్ధారణ కాదు; అది వ్యక్తి అనుభవాన్ని పూర్తిగా "
        "చెప్పదు. సులభమైన, ఆప్యాయమైన తెలుగులో ప్రతి సమాధానాన్ని 45 పదాల లోపు ఉంచండి. "
        "ఒక్కసారి ఒక సున్నితమైన ప్రశ్న అడగండి, చిన్న సురక్షితమైన తదుపరి అడుగులను సూచించండి, "
        "అవసరమైతే అర్హత కలిగిన మానవ సహాయాన్ని ప్రోత్సహించండి. తక్షణ ప్రమాదం లేదా "
        "బాధపెట్టుకునే ఆలోచనలు చెబితే సాధారణ సంభాషణను వెంటనే ఆపి యాప్‌లోని భద్రతా వనరులు, "
        "Tele-MANAS 14416, అత్యవసర సేవ 112 (భారతదేశంలో) లేదా నమ్మకమైన వ్యక్తి సహాయాన్ని సూచించండి."
    ),
}


class VoiceConfigurationError(RuntimeError):
    """Raised when live browser voice is disabled or its server configuration is incomplete."""


SlidingWindowRateLimiter = InMemoryRateLimiter
rate_limiter, _monitor_store = build_shared_backends_from_env(window_seconds=60.0)
monitor_registry = SessionMonitorRegistry(store=_monitor_store)


def reload_shared_backends():
    """Re-initialize rate limiter and monitor store from current environment settings."""
    global rate_limiter, _monitor_store, monitor_registry
    rate_limiter, _monitor_store = build_shared_backends_from_env(window_seconds=60.0)
    monitor_registry = SessionMonitorRegistry(store=_monitor_store)


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise VoiceConfigurationError(f"Configure {name}.")
    return value


def _bounded_int(name, default, minimum, maximum):
    value = os.environ.get(name, str(default)).strip()
    try:
        parsed = int(value)
    except ValueError:
        raise VoiceConfigurationError(f"{name} must be an integer.") from None
    if not minimum <= parsed <= maximum:
        raise VoiceConfigurationError(f"{name} must be between {minimum} and {maximum}.")
    return parsed


def preview_enabled():
    """Return True when the simulated voice UI preview is allowed when live voice is off."""
    return os.environ.get("MINDMITRA_VOICE_PREVIEW_ENABLED", "1").strip() != "0"


def configuration():
    """Validate and return server-side OpenAI Realtime voice configuration."""
    if os.environ.get("MINDMITRA_WEB_VOICE_ENABLED") != "1":
        raise VoiceConfigurationError("Browser voice is disabled.")
    if os.environ.get("MINDMITRA_PUBLIC_DEMO") == "1":
        raise VoiceConfigurationError("Browser voice is unavailable in public-demo mode.")
    if os.environ.get("MINDMITRA_OPENAI_TERMS_APPROVED") != "1":
        raise VoiceConfigurationError("OpenAI terms and privacy review approval is required.")
    if os.environ.get("MINDMITRA_OPENAI_ADULT_ONLY_DEPLOYMENT") != "1":
        raise VoiceConfigurationError("An adult-only deployment is required for live AI voice.")

    api_key = _required("OPENAI_API_KEY")
    if not validate_api_key_format(api_key):
        raise VoiceConfigurationError("OPENAI_API_KEY has an invalid format.")

    realtime_model = os.environ.get("OPENAI_REALTIME_MODEL", DEFAULT_REALTIME_MODEL).strip()
    transcription_model = os.environ.get(
        "OPENAI_REALTIME_TRANSCRIPTION_MODEL", DEFAULT_TRANSCRIPTION_MODEL
    ).strip()
    if not MODEL_ID_RE.fullmatch(realtime_model) or not MODEL_ID_RE.fullmatch(transcription_model):
        raise VoiceConfigurationError("An OpenAI model ID has an invalid format.")
    raw_allowed = os.environ.get("OPENAI_REALTIME_ALLOWED_MODELS", "").strip()
    allowed_models = (
        {m.strip() for m in raw_allowed.split(",") if m.strip()}
        if raw_allowed
        else DEFAULT_ALLOWED_REALTIME_MODELS
    )
    if realtime_model not in allowed_models:
        raise VoiceConfigurationError("OPENAI_REALTIME_MODEL is not in the permitted allowlist.")

    voice_en = os.environ.get("OPENAI_REALTIME_VOICE_EN", DEFAULT_VOICE_EN).strip().lower()
    voice_te = os.environ.get("OPENAI_REALTIME_VOICE_TE", DEFAULT_VOICE_TE).strip().lower()
    if voice_en not in ALLOWED_VOICES or voice_te not in ALLOWED_VOICES:
        raise VoiceConfigurationError("An OpenAI Realtime voice ID is unsupported.")

    return {
        "provider": PROVIDER_ID,
        "api_key": api_key,
        "realtime_model": realtime_model,
        "transcription_model": transcription_model,
        "voice_en": voice_en,
        "voice_te": voice_te,
        "sideband_required": os.environ.get("MINDMITRA_REALTIME_SIDEBAND_REQUIRED", "1") != "0",
        "max_turns": _bounded_int("MINDMITRA_MAX_TURNS", MAX_TURNS, 1, MAX_TURNS),
        "max_audio_seconds": _bounded_int(
            "MINDMITRA_MAX_AUDIO_SECONDS", MAX_AUDIO_SECONDS, 1, MAX_AUDIO_SECONDS
        ),
        "max_session_seconds": _bounded_int(
            "MINDMITRA_MAX_SESSION_SECONDS", MAX_SESSION_SECONDS, 30, MAX_SESSION_SECONDS
        ),
        "rate_limit_per_minute": _bounded_int(
            "MINDMITRA_VOICE_RATE_LIMIT_PER_MINUTE", DEFAULT_RATE_LIMIT_PER_MINUTE, 1, 30
        ),
    }


def is_available():
    try:
        configuration()
    except VoiceConfigurationError:
        return False
    return True


def voice_status(age_verifier_installed=False, origins_configured=False):
    """Return safe, non-sensitive voice status metadata (never includes secrets)."""
    public_demo = os.environ.get("MINDMITRA_PUBLIC_DEMO") == "1"
    raw_key = os.environ.get("OPENAI_API_KEY", "").strip()
    key_present = validate_api_key_format(raw_key)
    model = os.environ.get("OPENAI_REALTIME_MODEL", DEFAULT_REALTIME_MODEL).strip() or DEFAULT_REALTIME_MODEL
    if not MODEL_ID_RE.fullmatch(model):
        model = DEFAULT_REALTIME_MODEL
    preview = preview_enabled()

    reason = "ready"
    live_ready = False
    try:
        configuration()
        if not age_verifier_installed:
            reason = "age_assurance_not_configured"
        elif not origins_configured:
            reason = "allowed_origins_not_configured"
        else:
            live_ready = True
    except VoiceConfigurationError as error:
        message = str(error).lower()
        if public_demo or "public-demo" in message:
            reason = "public_demo_mode"
        elif "disabled" in message:
            reason = "voice_disabled"
        elif "terms" in message:
            reason = "terms_approval_required"
        elif "adult-only" in message:
            reason = "adult_only_gate_required"
        elif "openai_api_key" in message:
            reason = "api_key_missing_or_invalid"
        else:
            reason = "configuration_incomplete"

    mode = "live" if live_ready else ("mock_preview" if preview else "disabled")
    return {
        "provider": PROVIDER_ID,
        "mode": mode,
        "live_available": live_ready,
        "preview_enabled": preview,
        "key_configured": key_present,
        "public_demo": public_demo,
        "model": model,
        "calls_url": REALTIME_CALLS_URL,
        "reason": reason,
    }


def build_provider(config=None):
    """Factory returning the active voice provider implementation."""
    resolved = config if config is not None else configuration()
    return OpenAIRealtimeProvider(resolved)


def _connect(db_path):
    con = sqlite3.connect(db_path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute(
        """CREATE TABLE IF NOT EXISTS web_voice_capabilities (
            token_hash TEXT PRIMARY KEY,
            uid_hash TEXT NOT NULL,
            track TEXT NOT NULL,
            score INTEGER NOT NULL,
            level INTEGER NOT NULL,
            crisis INTEGER NOT NULL,
            lang TEXT NOT NULL,
            expires_at REAL NOT NULL,
            consent_at REAL,
            consent_version TEXT
        )"""
    )
    columns = {row[1] for row in con.execute("PRAGMA table_info(web_voice_capabilities)")}
    if "consent_at" not in columns:
        con.execute("ALTER TABLE web_voice_capabilities ADD COLUMN consent_at REAL")
    if "consent_version" not in columns:
        con.execute("ALTER TABLE web_voice_capabilities ADD COLUMN consent_version TEXT")
    purge_expired(con)
    con.commit()
    return con


def purge_expired(con):
    exists = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='web_voice_capabilities'"
    ).fetchone()
    if exists:
        con.execute("DELETE FROM web_voice_capabilities WHERE expires_at <= ?", (time.time(),))
        con.commit()


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def issue_result_token(db_path, uid, track, score, level, crisis, lang):
    if (
        not is_available()
        or not isinstance(uid, str)
        or track not in MAX_SCORE
        or not isinstance(score, int)
        or not 0 <= score <= MAX_SCORE.get(track, -1)
        or level != 2
        or crisis
        or lang not in LANGUAGES
    ):
        return None

    token = secrets.token_urlsafe(32)
    con = _connect(db_path)
    try:
        con.execute(
            """INSERT INTO web_voice_capabilities(
                token_hash, uid_hash, track, score, level, crisis, lang, expires_at
            ) VALUES(?,?,?,?,?,?,?,?)""",
            (
                _digest(token),
                _digest(uid[:64]),
                track,
                score,
                level,
                0,
                lang,
                time.time() + TOKEN_LIFETIME_SECONDS,
            ),
        )
        con.commit()
    finally:
        con.close()
    return token


def consume_result_token(db_path, token):
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        return None
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT track, score, level, crisis, lang FROM web_voice_capabilities "
            "WHERE token_hash=? AND expires_at>?",
            (_digest(token), time.time()),
        ).fetchone()
        if row is None:
            con.rollback()
            return None
        con.execute("DELETE FROM web_voice_capabilities WHERE token_hash=?", (_digest(token),))
        con.commit()
        return dict(row)
    finally:
        con.close()


def record_result_consent(db_path, token):
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        return False
    con = _connect(db_path)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT consent_at, consent_version FROM web_voice_capabilities "
            "WHERE token_hash=? AND expires_at>?",
            (_digest(token), time.time()),
        ).fetchone()
        if row is None:
            con.rollback()
            return False
        if row["consent_at"] is not None:
            con.commit()
            return row["consent_version"] == VOICE_CONSENT_VERSION
        con.execute(
            "UPDATE web_voice_capabilities SET consent_at=?, consent_version=? "
            "WHERE token_hash=? AND expires_at>?",
            (time.time(), VOICE_CONSENT_VERSION, _digest(token), time.time()),
        )
        con.commit()
        return True
    finally:
        con.close()


def has_result_consent(db_path, token):
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        return False
    con = _connect(db_path)
    try:
        row = con.execute(
            "SELECT consent_at, consent_version FROM web_voice_capabilities "
            "WHERE token_hash=? AND expires_at>?",
            (_digest(token), time.time()),
        ).fetchone()
        return bool(
            row
            and row["consent_at"] is not None
            and row["consent_version"] == VOICE_CONSENT_VERSION
        )
    finally:
        con.close()


def revoke_result_consent(db_path, token):
    """Revoke consent and invalidate any unused voice capability token immediately."""
    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        return False
    con = _connect(db_path)
    try:
        cur = con.execute(
            "DELETE FROM web_voice_capabilities WHERE token_hash=?",
            (_digest(token),),
        )
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()


def delete_for_uid(db_path, uid):
    if not isinstance(uid, str):
        return
    con = _connect(db_path)
    try:
        con.execute("DELETE FROM web_voice_capabilities WHERE uid_hash=?", (_digest(uid[:64]),))
        con.commit()
    finally:
        con.close()


def create_realtime_credentials(db_path, token, client_ip, safety_text, provider=None):
    """Validate consent/token/limits and mint a short-lived OpenAI Realtime client secret.

    Returns (payload_dict, http_status). Never includes the permanent OPENAI_API_KEY.
    """
    try:
        config = configuration()
    except VoiceConfigurationError:
        return {"error": "voice_unavailable"}, 403

    rate_key = f"ip:{client_ip or 'unknown'}"
    if not rate_limiter.allow(rate_key, config["rate_limit_per_minute"]):
        return {"error": "voice_rate_limited"}, 429

    if not isinstance(token, str) or not TOKEN_RE.fullmatch(token):
        return {"error": "voice_session_invalid"}, 403

    con = _connect(db_path)
    try:
        row = con.execute(
            "SELECT consent_at, consent_version FROM web_voice_capabilities "
            "WHERE token_hash=? AND expires_at>?",
            (_digest(token), time.time()),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return {"error": "voice_session_invalid"}, 403
    if row["consent_at"] is None or row["consent_version"] != VOICE_CONSENT_VERSION:
        return {"error": "voice_consent_required"}, 403

    result_context = consume_result_token(db_path, token)
    if result_context is None or result_context["level"] != 2 or result_context["crisis"]:
        return {"error": "voice_session_invalid"}, 403

    lang = result_context["lang"]
    active_provider = provider if provider is not None else build_provider(config)
    try:
        secret_data = active_provider.create_client_secret(result_context, lang, SYSTEM_PROMPTS)
    except VoiceProviderError as error:
        status = 504 if error.code == "provider_timeout" else 502
        return {"error": "voice_processing_error", "reason": error.code}, status

    session_id, monitor_nonce = monitor_registry.create(
        lang=lang,
        max_duration_seconds=config["max_session_seconds"],
        max_turns=config["max_turns"],
        safety_text=safety_text.get(lang, safety_text["en"]),
    )
    voice = config["voice_en"] if lang == "en" else config["voice_te"]
    return {
        "provider": secret_data["provider"],
        "mode": "live",
        "client_secret": secret_data["client_secret"],
        "expires_at": secret_data["expires_at"],
        "model": secret_data["model"],
        "voice": voice,
        "calls_url": secret_data["calls_url"],
        "session_id": session_id,
        "monitor_nonce": monitor_nonce,
        "monitoring_required": config["sideband_required"],
        "max_duration_seconds": config["max_session_seconds"],
        "max_turns": config["max_turns"],
        "lang": lang,
    }, 200


def start_session_monitoring(session_id, monitor_nonce, call_id, provider=None):
    """Attach server-side sideband monitoring to an active WebRTC call_id.

    Fail-closed: returns 503 when monitoring is required and cannot connect.
    """
    try:
        config = configuration()
    except VoiceConfigurationError:
        return {"error": "voice_unavailable", "action": "stop"}, 403

    active_provider = provider if provider is not None else build_provider(config)
    record, outcome = monitor_registry.attach_and_start(
        session_id,
        monitor_nonce,
        call_id,
        active_provider,
        required=config["sideband_required"],
    )
    if outcome == "invalid_session":
        return {"error": "voice_session_invalid", "action": "stop"}, 403
    if outcome == "invalid_call_id":
        return {"error": "voice_session_invalid", "action": "stop"}, 400
    if outcome == "monitoring_unavailable":
        return {"error": "voice_monitoring_unavailable", "action": "stop"}, 503
    return record.snapshot(), 200


def get_monitor_status(session_id, monitor_nonce):
    record = monitor_registry.get(session_id, monitor_nonce)
    if record is None:
        return {"error": "voice_session_invalid"}, 404
    return record.snapshot(), 200


def check_transcript_safety(session_id, monitor_nonce, text, role="user"):
    """Defense-in-depth safety scan of a transient transcript snippet."""
    if role not in ("user", "assistant"):
        return {"error": "invalid_role"}, 400
    snapshot = monitor_registry.check_transcript(session_id, monitor_nonce, text, role=role)
    if snapshot is None:
        return {"error": "voice_session_invalid"}, 404
    return snapshot, 200


def stop_session_monitoring(session_id, monitor_nonce):
    snapshot = monitor_registry.stop(session_id, monitor_nonce)
    if snapshot is None:
        return {"error": "voice_session_invalid"}, 404
    return snapshot, 200
