"""Shared-state backends for multi-worker rate limiting and voice monitor metadata.

Supports:
- Redis backend when ``MINDMITRA_REDIS_URL`` is configured (uses short timeouts and fails
  closed when Redis is unreachable or raises errors so security controls never silently bypass).
- Bounded thread-safe in-memory backend for local single-process development when Redis
  is not configured and ``MINDMITRA_REQUIRE_REDIS != "1"``.

Privacy invariant: monitor records store ONLY ephemeral status, hashed nonces, language,
and limits — NEVER raw audio, transcripts, or personal data.
"""

from abc import ABC, abstractmethod
from collections import deque
import json
import logging
import os
import threading
import time

LOGGER = logging.getLogger(__name__)
DEFAULT_REDIS_TIMEOUT = 2.0


class SharedStateUnavailable(RuntimeError):
    """Raised when required shared state (Redis) cannot be reached or fails."""


def _create_redis_client(redis_url, timeout=DEFAULT_REDIS_TIMEOUT):
    import redis

    return redis.Redis.from_url(
        redis_url,
        socket_connect_timeout=timeout,
        socket_timeout=timeout,
        decode_responses=True,
        retry_on_timeout=False,
    )


class RateLimiter(ABC):
    """Abstract sliding-window rate limiter."""

    backend_name = "abstract"

    @abstractmethod
    def allow(self, key, limit):
        """Return True if request is within limit, False otherwise (fail closed on errors)."""

    @abstractmethod
    def reset(self):
        """Clear local/test state."""

    def ping(self):
        return True


class InMemoryRateLimiter(RateLimiter):
    """Bounded, thread-safe in-memory sliding-window rate limiter (local dev / single worker)."""

    backend_name = "memory"

    def __init__(self, window_seconds=60.0, max_keys=2048):
        self._window = window_seconds
        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._buckets = {}

    def allow(self, key, limit):
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_keys:
                    stale = [k for k, v in self._buckets.items() if not v or v[-1] <= cutoff]
                    for k in stale:
                        self._buckets.pop(k, None)
                    if len(self._buckets) >= self._max_keys:
                        self._buckets.pop(next(iter(self._buckets)), None)
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def reset(self):
        with self._lock:
            self._buckets.clear()


class RedisRateLimiter(RateLimiter):
    """Multi-worker Redis sliding-window rate limiter (fails closed on errors)."""

    backend_name = "redis"

    def __init__(self, client, window_seconds=60.0, prefix="mm:rl:"):
        self._client = client
        self._window = window_seconds
        self._prefix = prefix

    def allow(self, key, limit):
        now_ms = int(time.time() * 1000)
        window_ms = int(self._window * 1000)
        redis_key = f"{self._prefix}{key}"
        member = f"{now_ms}-{threading.get_ident()}-{time.monotonic_ns()}"
        try:
            pipe = self._client.pipeline(transaction=True)
            pipe.zremrangebyscore(redis_key, 0, now_ms - window_ms)
            pipe.zcard(redis_key)
            pipe.zadd(redis_key, {member: now_ms})
            pipe.pexpire(redis_key, window_ms + 1000)
            results = pipe.execute()
            current_count = int(results[1])
            if current_count >= limit:
                try:
                    self._client.zrem(redis_key, member)
                except Exception:
                    pass
                return False
            return True
        except Exception:
            LOGGER.warning("Redis rate limiter error; failing closed.")
            return False

    def ping(self):
        try:
            return bool(self._client.ping())
        except Exception:
            return False

    def reset(self):
        # Intentionally safe: callers in tests pass dedicated fake clients.
        return None


class UnavailableRateLimiter(RateLimiter):
    """Fail-closed limiter used when Redis is required but unconfigured/unreachable."""

    backend_name = "unavailable"

    def allow(self, key, limit):
        return False

    def ping(self):
        return False

    def reset(self):
        return None


class SharedMonitorStore(ABC):
    """Abstract store for ephemeral voice monitor metadata (no transcripts or audio)."""

    backend_name = "abstract"

    @abstractmethod
    def save(self, session_id, data, ttl_seconds):
        pass

    @abstractmethod
    def load(self, session_id):
        pass

    @abstractmethod
    def delete(self, session_id):
        pass

    def ping(self):
        return True


class InMemoryMonitorStore(SharedMonitorStore):
    backend_name = "memory"

    def __init__(self, max_entries=500):
        self._lock = threading.Lock()
        self._items = {}
        self._max_entries = max_entries

    def _prune(self):
        now = time.time()
        expired = [k for k, (_, exp) in self._items.items() if exp <= now]
        for k in expired:
            self._items.pop(k, None)
        if len(self._items) > self._max_entries:
            oldest = sorted(self._items.items(), key=lambda kv: kv[1][1])
            for k, _ in oldest[: len(self._items) - self._max_entries]:
                self._items.pop(k, None)

    def save(self, session_id, data, ttl_seconds):
        with self._lock:
            self._prune()
            self._items[session_id] = (dict(data), time.time() + max(1, ttl_seconds))

    def load(self, session_id):
        with self._lock:
            self._prune()
            entry = self._items.get(session_id)
            return dict(entry[0]) if entry else None

    def delete(self, session_id):
        with self._lock:
            self._items.pop(session_id, None)


class RedisMonitorStore(SharedMonitorStore):
    """Shared Redis metadata store for multi-worker sideband monitor state."""

    backend_name = "redis"

    def __init__(self, client, prefix="mm:mon:"):
        self._client = client
        self._prefix = prefix

    def save(self, session_id, data, ttl_seconds):
        key = f"{self._prefix}{session_id}"
        try:
            self._client.setex(key, max(1, int(ttl_seconds)), json.dumps(data))
        except Exception:
            LOGGER.warning("Redis monitor store save failed; failing closed.")
            raise SharedStateUnavailable("Shared monitor store unavailable.") from None

    def load(self, session_id):
        key = f"{self._prefix}{session_id}"
        try:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            LOGGER.warning("Redis monitor store load failed; failing closed.")
            return None

    def delete(self, session_id):
        key = f"{self._prefix}{session_id}"
        try:
            self._client.delete(key)
        except Exception:
            LOGGER.warning("Redis monitor store delete failed.")

    def ping(self):
        try:
            return bool(self._client.ping())
        except Exception:
            return False


def build_shared_backends_from_env(window_seconds=60.0):
    """Create (rate_limiter, monitor_store) from environment configuration.

    - If ``MINDMITRA_REDIS_URL`` is set, attempts Redis with bounded 2s timeout.
      On error, fails closed (returns ``UnavailableRateLimiter`` and Redis/empty status).
    - If unset and ``MINDMITRA_REQUIRE_REDIS=1``, fails closed.
    - Otherwise returns safe local in-memory backends for single-process development.
    """
    redis_url = os.environ.get("MINDMITRA_REDIS_URL", "").strip()
    require_redis = os.environ.get("MINDMITRA_REQUIRE_REDIS", "0").strip() == "1"
    if not redis_url:
        if require_redis:
            LOGGER.warning("MINDMITRA_REQUIRE_REDIS=1 but MINDMITRA_REDIS_URL is unset; failing closed.")
            return UnavailableRateLimiter(), InMemoryMonitorStore()
        return InMemoryRateLimiter(window_seconds=window_seconds), InMemoryMonitorStore()
    try:
        client = _create_redis_client(redis_url)
        return RedisRateLimiter(client, window_seconds=window_seconds), RedisMonitorStore(client)
    except Exception:
        LOGGER.warning("Redis client initialization failed; failing closed.")
        return UnavailableRateLimiter(), InMemoryMonitorStore()
