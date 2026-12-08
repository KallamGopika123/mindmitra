"""Opt-in, turn-based browser voice conversations about eligible screening results."""

import base64
import hashlib
import json
import os
import re
import secrets
import sqlite3
import time

from simple_websocket import ConnectionClosed

from modules.gemini_services import GeminiProviderError, GeminiServices
from modules.safety import has_classifier_override, scan

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
TOKEN_LIFETIME_SECONDS = 10 * 60
MAX_AUDIO_SECONDS = 30
VOICE_CONSENT_VERSION = "v1"
MAX_TURNS = 8
MAX_SESSION_SECONDS = 10 * 60
MAX_SCORE = {"adult": 27, "older": 15}
TRACK_NAME = {"adult": "PHQ-9", "older": "GDS-15"}
LANGUAGES = {"en", "te"}
SYSTEM_PROMPTS = {
    "en": (
        "You are a brief, supportive AI guide discussing a person's MindMitra screening result. "
        "You are not a doctor, therapist, or emergency service. Explain only the supplied score-card "
        "facts in plain language. A screening score is not a diagnosis and cannot explain the whole "
        "person. Do not diagnose, prescribe, promise safety, or claim to contact anyone. Ask one "
        "gentle question at a time, offer low-risk next steps, and encourage qualified human support "
        "when useful. If the person describes immediate danger, tell them to use the app's safety "
        "resources and contact local emergency or trusted human support. Keep each reply under 45 words."
    ),
    "te": (
        "మీరు MindMitra స్క్రీనింగ్ ఫలితం గురించి మాట్లాడే సంక్షిప్త సహాయక AI మార్గదర్శి. "
        "మీరు డాక్టర్, థెరపిస్ట్ లేదా అత్యవసర సేవ కాదు. అందించిన స్కోర్ కార్డు వివరాలనే సరళంగా "
        "వివరించండి. స్క్రీనింగ్ స్కోరు నిర్ధారణ కాదు; అది వ్యక్తి అనుభవాన్ని పూర్తిగా వివరించదు. "
        "నిర్ధారణ చేయకండి, మందులు సూచించకండి, భద్రతకు హామీ ఇవ్వకండి, ఎవరికైనా సహాయం కోసం "
        "సంప్రదిస్తానని చెప్పకండి. ఒక్కసారి ఒక సున్నితమైన ప్రశ్న అడగండి, తక్కువ ప్రమాదం గల "
        "తదుపరి అడుగులు సూచించండి, అవసరమైతే అర్హత కలిగిన మానవ సహాయాన్ని ప్రోత్సహించండి. "
        "తక్షణ ప్రమాదం గురించి చెబితే యాప్‌లోని భద్రతా వనరులను మరియు స్థానిక అత్యవసర లేదా "
        "నమ్మకమైన వ్యక్తి సహాయాన్ని సూచించండి. ప్రతి సమాధానం 45 పదాల లోపు ఉండాలి."
    ),
}


class VoiceConfigurationError(RuntimeError):
    """Raised when browser voice is disabled or its server configuration is incomplete."""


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


def configuration():
    if os.environ.get("MINDMITRA_WEB_VOICE_ENABLED") != "1":
        raise VoiceConfigurationError("Browser voice is disabled.")
    if os.environ.get("MINDMITRA_PUBLIC_DEMO") == "1":
        raise VoiceConfigurationError("Browser voice is unavailable in public-demo mode.")
    if os.environ.get("MINDMITRA_GEMINI_PAID_TIER_CONFIRMED") != "1":
        raise VoiceConfigurationError("Gemini paid-tier approval is required.")
    if os.environ.get("MINDMITRA_GEMINI_TERMS_APPROVED") != "1":
        raise VoiceConfigurationError("Gemini terms approval is required.")
    if os.environ.get("MINDMITRA_GEMINI_ADULT_ONLY_DEPLOYMENT") != "1":
        raise VoiceConfigurationError("An adult-only deployment is required for Gemini.")

    api_key = _required("GEMINI_API_KEY")
    if len(api_key) > 256:
        raise VoiceConfigurationError("GEMINI_API_KEY has an invalid format.")
    model_names = {
        "chat_model": os.environ.get("GEMINI_CHAT_MODEL", "gemini-3.8-flash").strip(),
        "stt_model": os.environ.get("GEMINI_STT_MODEL", "gemini-3.5-transcribe").strip(),
        "tts_model": os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-lite-tts").strip(),
    }
    if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name) for name in model_names.values()):
        raise VoiceConfigurationError("A Gemini model ID has an invalid format.")
    voices = {
        "voice_en": os.environ.get("GEMINI_VOICE_EN", "Kore").strip(),
        "voice_te": os.environ.get("GEMINI_VOICE_TE", "Kore").strip(),
    }
    if any(not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", voice) for voice in voices.values()):
        raise VoiceConfigurationError("A Gemini voice ID has an invalid format.")
    try:
        GeminiServices({"api_key": api_key})
    except GeminiProviderError:
        raise VoiceConfigurationError("The Gemini SDK is unavailable.") from None

    return {
        "api_key": api_key,
        **model_names,
        **voices,
        "max_turns": _bounded_int("MINDMITRA_MAX_TURNS", MAX_TURNS, 1, MAX_TURNS),
        "max_audio_seconds": _bounded_int(
            "MINDMITRA_MAX_AUDIO_SECONDS", MAX_AUDIO_SECONDS, 1, MAX_AUDIO_SECONDS
        ),
    }


def is_available():
    try:
        configuration()
    except VoiceConfigurationError:
        return False
    return True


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


def delete_for_uid(db_path, uid):
    if not isinstance(uid, str):
        return
    con = _connect(db_path)
    try:
        con.execute("DELETE FROM web_voice_capabilities WHERE uid_hash=?", (_digest(uid[:64]),))
        con.commit()
    finally:
        con.close()


def _transcribe_pcm(config, pcm):
    max_bytes = 16_000 * 2 * config["max_audio_seconds"]
    if not pcm or len(pcm) > max_bytes or len(pcm) % 2:
        raise RuntimeError("The voice recording is empty or too large.")
    try:
        return GeminiServices(config).transcribe_pcm(pcm)
    except GeminiProviderError:
        raise RuntimeError("Gemini transcription failed.") from None


def _gemini_response(config, result_context, lang, history, user_text):
    try:
        return GeminiServices(config).generate_reply(
            result_context, lang, history, user_text, SYSTEM_PROMPTS
        )
    except GeminiProviderError:
        raise RuntimeError("Gemini AI response failed.") from None


def _synthesize_audio(config, lang, text):
    try:
        return GeminiServices(config).synthesize_audio(lang, text)
    except GeminiProviderError:
        raise RuntimeError("Gemini speech synthesis failed.") from None


def _classify_speech(config, text):
    try:
        return GeminiServices(config).classify_speech(text)
    except GeminiProviderError:
        raise RuntimeError("Gemini safety check failed.") from None


def _send_error(ws, key):
    ws.send(json.dumps({"type": "error", "key": key}))


def _send_reply(ws, text, audio, terminal=False):
    ws.send(json.dumps({
        "type": "reply",
        "text": text,
        "audio": base64.b64encode(audio).decode("ascii") if audio else None,
        "audio_unavailable": not bool(audio),
        "terminal": terminal,
    }))


def serve_session(ws, db_path, logger, safety_text):
    config = configuration()
    session_deadline = time.monotonic() + MAX_SESSION_SECONDS
    try:
        raw_start = ws.receive(timeout=MAX_SESSION_SECONDS)
    except ConnectionClosed:
        return
    if raw_start is None:
        _send_error(ws, "voice_session_timeout")
        ws.close()
        return
    if not isinstance(raw_start, str):
        _send_error(ws, "voice_session_invalid")
        ws.close()
        return
    try:
        start = json.loads(raw_start)
    except (TypeError, json.JSONDecodeError):
        _send_error(ws, "voice_session_invalid")
        ws.close()
        return
    if (
        not isinstance(start, dict)
        or start.get("type") != "start"
        or start.get("consent") is not True
        or not has_result_consent(db_path, start.get("token"))
    ):
        _send_error(ws, "voice_consent_required")
        ws.close()
        return

    result_context = consume_result_token(db_path, start.get("token"))
    if result_context is None or result_context["level"] != 2 or result_context["crisis"]:
        _send_error(ws, "voice_session_invalid")
        ws.close()
        return

    lang = result_context["lang"]
    ws.send(json.dumps({"type": "ready"}))
    audio_buffer = bytearray()
    history = []
    turns = 0
    max_turn_bytes = 16_000 * 2 * config["max_audio_seconds"]
    while True:
        remaining = session_deadline - time.monotonic()
        if remaining <= 0:
            _send_error(ws, "voice_session_timeout")
            ws.close()
            return
        try:
            message = ws.receive(timeout=remaining)
        except ConnectionClosed:
            return
        if message is None:
            _send_error(ws, "voice_session_timeout")
            ws.close()
            return
        if isinstance(message, bytes):
            audio_buffer.extend(message)
            if len(audio_buffer) > max_turn_bytes:
                _send_error(ws, "voice_recording_too_long")
                ws.close()
                return
            continue
        if not isinstance(message, str):
            continue
        try:
            command = json.loads(message)
        except (TypeError, json.JSONDecodeError):
            continue
        if not isinstance(command, dict):
            continue
        if command.get("type") == "end":
            ws.close()
            return
        if command.get("type") != "end_turn":
            continue
        if turns >= config["max_turns"]:
            _send_error(ws, "voice_turn_limit")
            ws.close()
            return
        turns += 1
        pcm = bytes(audio_buffer)
        audio_buffer.clear()
        if not pcm:
            _send_error(ws, "voice_no_speech")
            continue
        try:
            user_text = _transcribe_pcm(config, pcm)
        except RuntimeError:
            logger.warning("Browser voice transcription failed; audio omitted.")
            _send_error(ws, "voice_processing_error")
            ws.close()
            return
        if not user_text:
            _send_error(ws, "voice_no_speech")
            continue

        ws.send(json.dumps({"type": "transcript", "text": user_text}))
        try:
            if has_classifier_override(user_text):
                speech_is_safe = False
            else:
                speech_is_safe = scan(user_text)["risk"] == "none" and _classify_speech(
                    config, user_text
                )
        except RuntimeError:
            logger.warning("Browser voice safety check failed; transcript omitted.")
            _send_error(ws, "voice_processing_error")
            ws.close()
            return
        if not speech_is_safe:
            try:
                audio = _synthesize_audio(config, lang, safety_text[lang])
            except RuntimeError:
                logger.warning("Browser voice safety speech synthesis failed.")
                audio = None
            _send_reply(ws, safety_text[lang], audio, terminal=True)
            ws.close()
            return

        try:
            reply = _gemini_response(config, result_context, lang, history, user_text)
        except RuntimeError:
            logger.warning("Browser voice AI response failed; transcript omitted.")
            _send_error(ws, "voice_processing_error")
            ws.close()
            return
        terminal = scan(reply)["risk"] != "none"
        if terminal:
            reply = safety_text[lang]
        try:
            audio = _synthesize_audio(config, lang, reply)
        except RuntimeError:
            logger.warning("Browser voice speech synthesis failed; text reply only.")
            audio = None
        _send_reply(ws, reply, audio, terminal=terminal)
        if terminal:
            ws.close()
            return
        history.extend([
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": reply},
        ])
