import asyncio
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import TooManyRequestsException


class SlidingWindowRateLimiter:
    """In-memory async sliding-window rate limiter keyed by (scope, client_ip)."""

    def __init__(self, max_buckets: int = 10000) -> None:
        self._buckets: dict[tuple[str, str], deque[float]] = {}
        self._lock = asyncio.Lock()
        self._max_buckets = max_buckets

    async def check(self, scope: str, client_key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket_key = (scope, client_key)

        async with self._lock:
            if len(self._buckets) > self._max_buckets:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] < cutoff
                ]
                for k in stale_keys:
                    self._buckets.pop(k, None)

            dq = self._buckets.setdefault(bucket_key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
                raise TooManyRequestsException(retry_after=retry_after)

            dq.append(now)

    def reset(self) -> None:
        self._buckets.clear()


_limiter = SlidingWindowRateLimiter()


def reset_rate_limiter() -> None:
    """Clear rate limiter state (intended for test isolation)."""
    _limiter.reset()


def extract_client_ip(request: Request) -> str:
    """Extract client IP safely without trusting spoofable headers unless explicitly configured."""
    settings = get_settings()
    if settings.trust_proxy_headers:
        real_ip = request.headers.get("x-real-ip")
        if real_ip and real_ip.strip():
            return real_ip.strip()[:64]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(scope: str, max_requests: int, window_seconds: int) -> Callable[..., object]:
    """FastAPI dependency enforcing a per-IP sliding-window rate limit."""

    async def _dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return
        client_ip = extract_client_ip(request)
        await _limiter.check(
            scope=scope,
            client_key=client_ip,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )

    return _dependency
