"""OpenAI Realtime API provider and server-side sideband safety monitor.

Implements the generally available OpenAI Realtime API over WebRTC:
- Short-lived client secrets minted server-side via POST /v1/realtime/client_secrets
- Optional server-side sideband WebSocket monitoring via wss://api.openai.com/v1/realtime?call_id=...
- Zero permanent key exposure to browser clients
- Zero transcript or audio persistence; strictly redacted logging
- Fail-closed behavior on monitoring or safety-check errors
"""

from abc import ABC, abstractmethod
import hashlib
import json
import logging
import re
import secrets
import threading
import time

import httpx

from modules.safety import has_classifier_override, scan

LOGGER = logging.getLogger(__name__)

PROVIDER_ID = "openai-realtime"
CLIENT_SECRETS_URL = "https://api.openai.com/v1/realtime/client_secrets"
REALTIME_CALLS_URL = "https://api.openai.com/v1/realtime/calls"
REALTIME_WS_URL = "wss://api.openai.com/v1/realtime"

DEFAULT_REALTIME_MODEL = "gpt-realtime-2.1"
DEFAULT_TRANSCRIPTION_MODEL = "gpt-4o-mini-transcribe"
DEFAULT_VOICE_EN = "marin"
DEFAULT_VOICE_TE = "marin"
DEFAULT_ALLOWED_REALTIME_MODELS = frozenset({
    "gpt-realtime-2.1",
    "gpt-realtime",
    "gpt-realtime-mini",
    "gpt-4o-realtime-preview",
})

ALLOWED_VOICES = frozenset({
    "alloy", "ash", "ballad", "cedar", "coral",
    "echo", "marin", "sage", "shimmer", "verse",
})
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
CALL_ID_RE = re.compile(r"^[A-Za-z0-9._-]{6,160}$")
API_KEY_MIN_LEN = 20
API_KEY_MAX_LEN = 256
MAX_TRANSCRIPT_CHARS = 1500
TRACK_NAME = {"adult": "PHQ-9", "older": "GDS-15"}
SCORE_MAX = {"adult": 27, "older": 15}


class VoiceProviderError(RuntimeError):
    """Base error raised when a voice provider operation fails safely."""

    def __init__(self, message, status_code=None, code="provider_error"):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class OpenAIRealtimeError(VoiceProviderError):
    """Raised when an OpenAI Realtime request fails or returns an invalid payload."""


class VoiceProvider(ABC):
    """Modular provider contract so MindMitra can switch or add voice engines."""

    provider_id = "abstract"

    @abstractmethod
    def create_client_secret(self, result_context, lang, system_prompts):
        """Mint a short-lived client credential for browser WebRTC connection."""


def validate_api_key_format(api_key):
    """Return True if value matches an OpenAI API key shape without logging it."""
    if not isinstance(api_key, str):
        return False
    value = api_key.strip()
    if not (API_KEY_MIN_LEN <= len(value) <= API_KEY_MAX_LEN):
        return False
    if any(ch.isspace() for ch in value):
        return False
    return value.startswith("sk-")


def build_result_summary(result_context):
    """Return minimal, non-identifying score-card facts only."""
    track = result_context.get("track")
    score = result_context.get("score")
    if track not in TRACK_NAME or not isinstance(score, int):
        raise OpenAIRealtimeError("Invalid screening context for Realtime session.", code="invalid_context")
    return (
        f"Questionnaire: {TRACK_NAME[track]}; "
        f"score: {score}/{SCORE_MAX[track]}; "
        "displayed result level: moderate (level 2); "
        "crisis flag: false. "
        "Do not recalculate or change this score or level, and do not diagnose."
    )


def build_realtime_session_payload(result_context, lang, config, system_prompts):
    """Build the GA POST /v1/realtime/client_secrets request body."""
    if lang not in system_prompts:
        lang = "en"
    voice_key = "voice_en" if lang == "en" else "voice_te"
    instructions = (
        f"{system_prompts[lang]}\n\n"
        f"Minimal score-card context: {build_result_summary(result_context)}"
    )
    return {
        "session": {
            "type": "realtime",
            "model": config["realtime_model"],
            "instructions": instructions,
            "output_modalities": ["audio"],
            "audio": {
                "input": {
                    "transcription": {
                        "model": config["transcription_model"],
                        "language": lang,
                    },
                    "turn_detection": {
                        "type": "semantic_vad",
                        "eagerness": "medium",
                        "create_response": True,
                        "interrupt_response": True,
                    },
                },
                "output": {
                    "voice": config[voice_key],
                },
            },
        }
    }


def _safe_error_log(operation, status_code=None, reason="UNKNOWN"):
    clean_reason = reason if re.fullmatch(r"[A-Za-z0-9_]{1,40}", str(reason)) else "UNKNOWN"
    if isinstance(status_code, int):
        LOGGER.warning("OpenAI Realtime %s failed (HTTP %s, %s).", operation, status_code, clean_reason)
    else:
        LOGGER.warning("OpenAI Realtime %s failed (%s).", operation, clean_reason)


class OpenAIRealtimeProvider(VoiceProvider):
    """OpenAI Realtime API (WebRTC + client_secrets + sideband monitor)."""

    provider_id = PROVIDER_ID

    def __init__(self, config, http_client_factory=None, ws_connector=None):
        self._config = config
        self._http_client_factory = http_client_factory or (
            lambda: httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0))
        )
        self._ws_connector = ws_connector

    def create_client_secret(self, result_context, lang, system_prompts):
        """Call POST /v1/realtime/client_secrets and return only ephemeral metadata."""
        api_key = self._config.get("api_key", "")
        if not validate_api_key_format(api_key):
            raise OpenAIRealtimeError("OpenAI API key is missing or invalid.", code="invalid_api_key")

        payload = build_realtime_session_payload(result_context, lang, self._config, system_prompts)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        last_error = None
        for attempt in range(3):
            try:
                with self._http_client_factory() as client:
                    response = client.post(CLIENT_SECRETS_URL, headers=headers, json=payload)
            except httpx.TimeoutException:
                _safe_error_log("client_secret", reason="TIMEOUT")
                last_error = OpenAIRealtimeError(
                    "OpenAI Realtime service timed out.", status_code=504, code="provider_timeout"
                )
                if attempt < 2:
                    time.sleep(0.3 * (2 ** attempt))
                    continue
                raise last_error from None
            except httpx.HTTPError:
                _safe_error_log("client_secret", reason="NETWORK_ERROR")
                last_error = OpenAIRealtimeError(
                    "OpenAI Realtime service is unreachable.", status_code=502, code="provider_unreachable"
                )
                if attempt < 2:
                    time.sleep(0.3 * (2 ** attempt))
                    continue
                raise last_error from None

            if response.status_code in (502, 503, 504) and attempt < 2:
                _safe_error_log("client_secret", status_code=response.status_code, reason="TRANSIENT_HTTP")
                time.sleep(0.3 * (2 ** attempt))
                continue

            if response.status_code >= 400:
                _safe_error_log("client_secret", status_code=response.status_code, reason="HTTP_ERROR")
                code = "provider_auth_error" if response.status_code in (401, 403) else "provider_http_error"
                raise OpenAIRealtimeError(
                    "OpenAI Realtime rejected the session credential request.",
                    status_code=response.status_code,
                    code=code,
                )

            try:
                body = response.json()
            except ValueError:
                _safe_error_log("client_secret", status_code=response.status_code, reason="INVALID_JSON")
                raise OpenAIRealtimeError(
                    "OpenAI Realtime returned invalid JSON.", code="invalid_provider_response"
                ) from None

            return self._validate_client_secret_response(body, api_key)

        raise last_error or OpenAIRealtimeError("OpenAI Realtime request failed.", code="provider_error")

    def _validate_client_secret_response(self, body, permanent_api_key):
        if not isinstance(body, dict):
            raise OpenAIRealtimeError(
                "OpenAI Realtime returned an unexpected response shape.", code="invalid_provider_response"
            )
        token_value = body.get("value")
        expires_at = body.get("expires_at")
        if not isinstance(token_value, str) or len(token_value.strip()) < 10:
            raise OpenAIRealtimeError(
                "OpenAI Realtime did not return a temporary client secret.", code="invalid_provider_response"
            )
        token_value = token_value.strip()
        if token_value == permanent_api_key or token_value.startswith("sk-proj-"):
            # Defense-in-depth: never pass a permanent key back to the browser.
            raise OpenAIRealtimeError(
                "Provider returned an unexpected credential type.", code="invalid_provider_response"
            )
        if not isinstance(expires_at, (int, float)) or isinstance(expires_at, bool):
            raise OpenAIRealtimeError(
                "OpenAI Realtime did not return a valid expiry timestamp.", code="invalid_provider_response"
            )
        if expires_at <= time.time():
            raise OpenAIRealtimeError(
                "OpenAI Realtime returned an already-expired client secret.", code="expired_client_secret"
            )
        session = body.get("session") if isinstance(body.get("session"), dict) else {}
        return {
            "provider": self.provider_id,
            "client_secret": token_value,
            "expires_at": int(expires_at),
            "model": session.get("model") or self._config["realtime_model"],
            "calls_url": REALTIME_CALLS_URL,
        }

    def open_sideband_connection(self, call_id):
        """Open a server-side sideband WebSocket bound to an active WebRTC call_id."""
        if not isinstance(call_id, str) or not CALL_ID_RE.fullmatch(call_id):
            raise OpenAIRealtimeError("Invalid WebRTC call identifier.", code="invalid_call_id")
        api_key = self._config.get("api_key", "")
        if not validate_api_key_format(api_key):
            raise OpenAIRealtimeError("OpenAI API key is missing or invalid.", code="invalid_api_key")
        url = f"{REALTIME_WS_URL}?call_id={call_id}"
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            if self._ws_connector is not None:
                return self._ws_connector(url, headers)
            from websockets.sync.client import connect

            return connect(url, additional_headers=headers, open_timeout=8, close_timeout=3)
        except Exception:
            _safe_error_log("sideband_connect", reason="CONNECT_FAILED")
            raise OpenAIRealtimeError(
                "Server-side safety monitoring could not connect.", code="monitoring_unavailable"
            ) from None


def evaluate_transcript_safety(text, role="user"):
    """Evaluate a transient transcript snippet without storing or returning it.

    Returns (is_safe, reason_code).
    """
    if not isinstance(text, str):
        return False, "invalid_transcript"
    trimmed = text.strip()[:MAX_TRANSCRIPT_CHARS]
    if not trimmed:
        return True, "empty"
    if role == "user" and has_classifier_override(trimmed):
        return False, "override_detected"
    result = scan(trimmed)
    if result["risk"] != "none":
        return False, f"crisis_{result['risk']}"
    return True, "ok"


def _extract_event_transcript(event):
    """Return (role, transcript_text) for transcript events, else (None, None)."""
    if not isinstance(event, dict):
        return None, None
    etype = event.get("type", "")
    if etype == "conversation.item.input_audio_transcription.completed":
        return "user", event.get("transcript")
    if etype in ("response.audio_transcript.done", "response.output_audio_transcript.done"):
        return "assistant", event.get("transcript")
    return None, None


class SidebandMonitor:
    """Monitors a live WebRTC session via OpenAI's server-side sideband WebSocket.

    Fail-closed design: if safety triggers or monitoring drops unexpectedly,
    the session transitions to a terminal state so the browser disconnects WebRTC.
    """

    def __init__(self, ws, session_record, stop_event, max_duration_seconds=600, max_turns=8):
        self._ws = ws
        self._record = session_record
        self._stop_event = stop_event
        self._deadline = time.monotonic() + max_duration_seconds
        self._max_turns = max_turns
        self._turns = 0
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, name="mindmitra-sideband", daemon=True)
        self._thread.start()

    def _cancel_ai_response(self):
        try:
            self._ws.send(json.dumps({"type": "response.cancel"}))
        except Exception:
            pass

    def _close_ws(self):
        try:
            self._ws.close()
        except Exception:
            pass

    def _run(self):
        try:
            while not self._stop_event.is_set():
                remaining = self._deadline - time.monotonic()
                if remaining <= 0:
                    self._cancel_ai_response()
                    self._record.terminate("session_timeout")
                    break
                try:
                    raw = self._ws.recv(timeout=min(remaining, 1.0))
                except TimeoutError:
                    continue
                except Exception:
                    if not self._stop_event.is_set():
                        _safe_error_log("sideband_recv", reason="DISCONNECTED")
                        self._record.terminate("monitoring_unavailable")
                    break
                if raw is None:
                    if not self._stop_event.is_set():
                        self._record.terminate("monitoring_unavailable")
                    break
                if not isinstance(raw, str):
                    continue
                try:
                    event = json.loads(raw)
                except ValueError:
                    continue
                role, text = _extract_event_transcript(event)
                if role is None:
                    continue
                if role == "user":
                    self._turns += 1
                    if self._turns > self._max_turns:
                        self._cancel_ai_response()
                        self._record.terminate("turn_limit")
                        break
                is_safe, reason = evaluate_transcript_safety(text, role=role)
                if not is_safe:
                    self._cancel_ai_response()
                    self._record.terminate("crisis_stopped", safety_reason=reason)
                    break
        finally:
            self._close_ws()


class _MonitorRecord:
    """In-memory ephemeral state for one active voice session (zero transcripts stored)."""

    def __init__(self, session_id, nonce_hash, lang, max_duration_seconds, max_turns, expires_at, safety_text):
        self.lock = threading.Lock()
        self.session_id = session_id
        self.nonce_hash = nonce_hash
        self.lang = lang
        self.max_duration_seconds = max_duration_seconds
        self.max_turns = max_turns
        self.expires_at = expires_at
        self.safety_text = safety_text
        self.status = "pending"
        self.reason = None
        self.safety_reason = None
        self.call_id = None
        self.stop_event = threading.Event()
        self.monitor = None
        self.turns = 0

    def verify_nonce(self, nonce):
        if not isinstance(nonce, str) or len(nonce) < 16:
            return False
        candidate = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
        return secrets.compare_digest(candidate, self.nonce_hash)

    def terminate(self, status, safety_reason=None):
        with self.lock:
            if self.status in ("crisis_stopped", "ended", "terminated"):
                return
            self.status = status
            self.safety_reason = safety_reason
            self.stop_event.set()

    def snapshot(self):
        with self.lock:
            payload = {
                "session_id": self.session_id,
                "status": self.status,
                "lang": self.lang,
                "max_duration_seconds": self.max_duration_seconds,
                "max_turns": self.max_turns,
            }
            if self.status == "crisis_stopped":
                payload["crisis"] = True
                payload["safety_text"] = self.safety_text
            elif self.status in ("monitoring_unavailable", "session_timeout", "turn_limit", "terminated"):
                payload["error"] = self.status
            return payload


class SessionMonitorRegistry:
    """Bounded, thread-safe registry for Realtime session safety monitors.

    Supports an optional shared store (e.g., Redis) so multiple workers can observe
    ephemeral session status/crisis stops without ever storing transcripts or audio.
    """

    def __init__(self, max_entries=500, store=None):
        self._lock = threading.Lock()
        self._records = {}
        self._max_entries = max_entries
        self._store = store

    def _sync_store(self, record):
        if self._store is None:
            return
        ttl = max(1, int(record.expires_at - time.time()))
        self._store.save(record.session_id, {
            "session_id": record.session_id,
            "nonce_hash": record.nonce_hash,
            "status": record.status,
            "safety_reason": record.safety_reason,
            "safety_text": record.safety_text,
            "lang": record.lang,
            "max_duration_seconds": record.max_duration_seconds,
            "max_turns": record.max_turns,
            "expires_at": record.expires_at,
            "turns": record.turns,
        }, ttl)

    def _prune(self):
        now = time.time()
        expired = [sid for sid, rec in self._records.items() if rec.expires_at <= now]
        for sid in expired:
            rec = self._records.pop(sid)
            rec.stop_event.set()
        if len(self._records) > self._max_entries:
            oldest = sorted(self._records.items(), key=lambda item: item[1].expires_at)
            for sid, rec in oldest[: len(self._records) - self._max_entries]:
                rec.stop_event.set()
                self._records.pop(sid, None)

    def create(self, lang, max_duration_seconds, max_turns, safety_text):
        session_id = secrets.token_urlsafe(18)
        nonce = secrets.token_urlsafe(24)
        nonce_hash = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
        expires_at = time.time() + max_duration_seconds + 60
        record = _MonitorRecord(
            session_id, nonce_hash, lang, max_duration_seconds, max_turns, expires_at, safety_text
        )
        with self._lock:
            self._prune()
            self._records[session_id] = record
        self._sync_store(record)
        return session_id, nonce

    def get(self, session_id, nonce):
        if not isinstance(session_id, str):
            return None
        with self._lock:
            self._prune()
            record = self._records.get(session_id)
        if record is None and self._store is not None:
            data = self._store.load(session_id)
            if isinstance(data, dict) and data.get("expires_at", 0) > time.time():
                record = _MonitorRecord(
                    data["session_id"],
                    data["nonce_hash"],
                    data["lang"],
                    data["max_duration_seconds"],
                    data["max_turns"],
                    data["expires_at"],
                    data.get("safety_text", ""),
                )
                record.status = data.get("status", "pending")
                record.safety_reason = data.get("safety_reason")
                record.turns = int(data.get("turns", 0))
        if record is None or not record.verify_nonce(nonce):
            return None
        return record

    def attach_and_start(self, session_id, nonce, call_id, provider, required=True):
        record = self.get(session_id, nonce)
        if record is None:
            return None, "invalid_session"
        if not isinstance(call_id, str) or not CALL_ID_RE.fullmatch(call_id):
            record.terminate("terminated")
            return None, "invalid_call_id"
        with record.lock:
            if record.status != "pending":
                return record, "already_started" if record.status == "active" else record.status
            record.call_id = call_id
        try:
            ws = provider.open_sideband_connection(call_id)
        except VoiceProviderError:
            if required:
                record.terminate("monitoring_unavailable")
                return record, "monitoring_unavailable"
            with record.lock:
                record.status = "active_unmonitored"
            return record, "ok"
        monitor = SidebandMonitor(
            ws,
            record,
            record.stop_event,
            max_duration_seconds=record.max_duration_seconds,
            max_turns=record.max_turns,
        )
        with record.lock:
            record.monitor = monitor
            record.status = "active"
        self._sync_store(record)
        monitor.start()
        return record, "ok"

    def check_transcript(self, session_id, nonce, text, role="user"):
        record = self.get(session_id, nonce)
        if record is None:
            return None
        is_safe, reason = evaluate_transcript_safety(text, role=role)
        if not is_safe:
            with record.lock:
                mon = record.monitor
            if mon is not None:
                mon._cancel_ai_response()
            record.terminate("crisis_stopped", safety_reason=reason)
        elif role == "user":
            with record.lock:
                record.turns += 1
                over = record.turns > record.max_turns
            if over:
                record.terminate("turn_limit")
        self._sync_store(record)
        return record.snapshot()

    def stop(self, session_id, nonce):
        record = self.get(session_id, nonce)
        if record is None:
            return None
        record.terminate("ended")
        with self._lock:
            self._records.pop(session_id, None)
        if self._store is not None:
            self._store.delete(session_id)
        return record.snapshot()

    def clear(self):
        with self._lock:
            for rec in self._records.values():
                rec.stop_event.set()
            self._records.clear()
