"""Production-ready age-assurance verification interface (fail-closed by default).

CRITICAL SAFETY INVARIANT:
MindMitra never treats self-reported age (from form input, JSON body, or query params)
as verified adulthood. Live AI voice remains disabled unless a trusted server-side
age-assurance verifier is configured via ``app.extensions["mindmitra_age_assurance_verifier"]``.

Supported adapter:
- ``SignedAssertionAgeVerifier``: validates a short-lived HMAC-SHA256 signed assertion
  issued by a trusted upstream identity / age-verification gateway in the
  ``X-MindMitra-Age-Assertion`` HTTP header.
  Format: ``<base64url(json_payload)>.<base64url(hmac_sha256_sig)>``
  Required JSON claims: ``sub`` (non-empty str), ``verified_adult`` (literal True),
  ``iat`` (unix epoch), ``exp`` (unix epoch, future, lifetime <= max_ttl).
  Optional claim: ``iss`` (checked if ``MINDMITRA_AGE_ASSURANCE_ISSUER`` is set).
"""

from abc import ABC, abstractmethod
import base64
import hashlib
import hmac
import json
import os
import time

ASSERTION_HEADER = "X-MindMitra-Age-Assertion"
MIN_SECRET_LENGTH = 32
DEFAULT_MAX_TTL_SECONDS = 3600
MAX_HEADER_LENGTH = 4096
CLOCK_SKEW_SECONDS = 30


class AgeAssuranceProvider(ABC):
    """Abstract contract for genuine upstream age-assurance verification."""

    @abstractmethod
    def verify_adult(self, request):
        """Return True ONLY when a trusted upstream verification confirms age >= 18."""

    def __call__(self, request):
        return self.verify_adult(request) is True


class NullAgeAssuranceProvider(AgeAssuranceProvider):
    """Fail-closed default when no genuine age-assurance provider is configured."""

    def verify_adult(self, request):
        return False


def _b64url_decode(segment):
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


def _b64url_encode(raw_bytes):
    return base64.urlsafe_b64encode(raw_bytes).rstrip(b"=").decode("ascii")


def sign_age_assertion(payload, secret):
    """Server-side helper for tests and trusted gateway integration (never expose secret to browsers)."""
    if not isinstance(secret, str) or len(secret) < MIN_SECRET_LENGTH:
        raise ValueError("Age-assurance signing secret must be at least 32 characters.")
    if not isinstance(payload, dict):
        raise ValueError("Assertion payload must be a JSON object.")
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = _b64url_encode(hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


class SignedAssertionAgeVerifier(AgeAssuranceProvider):
    """Verifies HMAC-SHA256 signed adult-assurance assertions from a trusted upstream gateway."""

    def __init__(self, secret, issuer="", max_ttl_seconds=DEFAULT_MAX_TTL_SECONDS, header_name=ASSERTION_HEADER):
        if not isinstance(secret, str) or len(secret.strip()) < MIN_SECRET_LENGTH:
            raise ValueError(f"Age-assurance secret must be at least {MIN_SECRET_LENGTH} characters.")
        self._secret = secret.strip().encode("utf-8")
        self._issuer = issuer.strip() if isinstance(issuer, str) else ""
        self._max_ttl = max(60, min(int(max_ttl_seconds), 86400))
        self._header_name = header_name

    def verify_token(self, token):
        """Return True iff the signed assertion is valid, fresh, and affirms verified_adult=True."""
        if not isinstance(token, str):
            return False
        token = token.strip()
        if not token or len(token) > MAX_HEADER_LENGTH or token.count(".") != 1:
            return False
        body_b64, sig_b64 = token.split(".", 1)
        if not body_b64 or not sig_b64:
            return False
        expected_sig = _b64url_encode(
            hmac.new(self._secret, body_b64.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig_b64, expected_sig):
            return False
        try:
            payload = json.loads(_b64url_decode(body_b64).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return False
        if not isinstance(payload, dict):
            return False
        if payload.get("verified_adult") is not True:
            return False
        sub = payload.get("sub")
        if not isinstance(sub, str) or not sub.strip():
            return False
        if self._issuer and payload.get("iss") != self._issuer:
            return False
        iat = payload.get("iat")
        exp = payload.get("exp")
        if (
            not isinstance(iat, (int, float))
            or isinstance(iat, bool)
            or not isinstance(exp, (int, float))
            or isinstance(exp, bool)
        ):
            return False
        now = time.time()
        if iat > now + CLOCK_SKEW_SECONDS:
            return False
        if exp <= now:
            return False
        if (exp - iat) <= 0 or (exp - iat) > self._max_ttl:
            return False
        return True

    def verify_adult(self, request):
        if request is None:
            return False
        headers = getattr(request, "headers", None)
        if headers is None:
            return False
        return self.verify_token(headers.get(self._header_name, ""))


def build_age_assurance_verifier_from_env():
    """Return a configured verifier ONLY when explicitly enabled with valid server secret.

    Returns ``None`` (fail-closed) when unconfigured or invalid.
    """
    provider = os.environ.get("MINDMITRA_AGE_ASSURANCE_PROVIDER", "").strip().lower()
    if provider != "signed_assertion":
        return None
    secret = os.environ.get("MINDMITRA_AGE_ASSURANCE_SECRET", "").strip()
    if len(secret) < MIN_SECRET_LENGTH:
        return None
    issuer = os.environ.get("MINDMITRA_AGE_ASSURANCE_ISSUER", "").strip()
    raw_ttl = os.environ.get("MINDMITRA_AGE_ASSURANCE_MAX_TTL_SECONDS", str(DEFAULT_MAX_TTL_SECONDS)).strip()
    try:
        max_ttl = int(raw_ttl)
    except ValueError:
        return None
    return SignedAssertionAgeVerifier(secret=secret, issuer=issuer, max_ttl_seconds=max_ttl)
