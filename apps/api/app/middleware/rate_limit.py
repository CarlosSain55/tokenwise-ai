"""Per-client rate limiting for analysis endpoints.

Two stores:
  MemoryRateLimitStore  sliding window inside one process (default, no setup)
  RedisRateLimitStore   fixed window shared by every process/serverless instance
"""

import logging
from collections import defaultdict, deque
from collections.abc import Callable, Iterable
from threading import Lock
from time import monotonic, time
from typing import Protocol

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# Endpoints that perform tokenization and ranking.
LIMITED_PATHS = frozenset(
    {"/api/v1/optimization/analyze", "/api/v1/context/select", "/api/v1/tokens/count"}
)


class RateLimitStore(Protocol):
    async def hit(self, key: str, limit: int, window: int) -> int | None:
        """Register a request. Return seconds to wait if over the limit, else None."""


class MemoryRateLimitStore:
    """Sliding window per key, in this process only."""

    def __init__(self) -> None:
        self._requests: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def hit(self, key: str, limit: int, window: int) -> int | None:
        now = monotonic()
        with self._lock:
            # Remove expired entries to limit memory growth.
            for existing in list(self._requests):
                timestamps = self._requests[existing]
                while timestamps and now - timestamps[0] >= window:
                    timestamps.popleft()
                if not timestamps:
                    del self._requests[existing]

            timestamps = self._requests[key]
            if len(timestamps) >= limit:
                return max(1, int(window - (now - timestamps[0])) + 1)
            timestamps.append(now)
            return None


class RedisRateLimitStore:
    """Fixed window counter in Redis, shared across instances.

    Fails open (allows the request) if Redis is unreachable, and logs it:
    availability is preferred over blocking every user because of a cache outage.
    """

    def __init__(self, client) -> None:
        self._redis = client

    @classmethod
    def from_url(cls, url: str) -> "RedisRateLimitStore":
        import redis.asyncio as redis  # optional dependency

        return cls(redis.from_url(url))

    async def hit(self, key: str, limit: int, window: int) -> int | None:
        now = time()
        bucket = int(now // window)
        redis_key = f"tokenwise:rl:{key}:{bucket}"
        try:
            count = await self._redis.incr(redis_key)
            if count == 1:
                await self._redis.expire(redis_key, window)
        except Exception:
            logger.warning("Rate limit store unavailable; allowing request", exc_info=True)
            return None
        if count > limit:
            return max(1, int((bucket + 1) * window - now) + 1)
        return None


class RateLimitMiddleware:
    """Pure ASGI middleware applying a store-backed limit per client IP."""

    def __init__(
        self,
        app,
        max_requests: int = 30,
        window_seconds: int = 60,
        paths: Iterable[str] = LIMITED_PATHS,
        store: RateLimitStore | None = None,
        trust_proxy_headers: bool = False,
        user_max_requests: int | None = None,
        identify_user: Callable[[str], str | None] | None = None,
    ):
        if max_requests < 1 or window_seconds < 1:
            raise ValueError("Rate limit settings must be positive")

        self.app = app
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.paths = frozenset(paths)
        self.store = store or MemoryRateLimitStore()
        self.trust_proxy_headers = trust_proxy_headers
        # Signed-in users are limited per account (bearer token), with their own limit.
        self.user_max_requests = user_max_requests or max_requests
        self.identify_user = identify_user

    def _client_ip(self, scope) -> str:
        # Forwarding headers are spoofable; only trust them behind a known proxy.
        if self.trust_proxy_headers:
            forwarded = Headers(scope=scope).get("x-forwarded-for")
            if forwarded:
                return forwarded.split(",")[0].strip()
        client = scope.get("client")
        return client[0] if client else "unknown"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] not in self.paths or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        key, limit = f"ip:{self._client_ip(scope)}", self.max_requests
        if self.identify_user is not None:
            authorization = Headers(scope=scope).get("authorization")
            subject = self.identify_user(authorization) if authorization else None
            if subject:
                key, limit = f"user:{subject}", self.user_max_requests

        retry_after = await self.store.hit(key, limit, self.window_seconds)
        if retry_after is not None:
            response = JSONResponse(
                {"detail": "Rate limit exceeded. Try again later."},
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)


def build_store(backend: str, redis_url: str | None) -> RateLimitStore:
    if backend == "redis":
        if not redis_url:
            raise ValueError("RATE_LIMIT_BACKEND=redis requires REDIS_URL")
        return RedisRateLimitStore.from_url(redis_url)
    return MemoryRateLimitStore()
