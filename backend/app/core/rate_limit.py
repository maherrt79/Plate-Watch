from collections import defaultdict, deque
from math import ceil
from threading import Lock
import time
from typing import Deque, Dict, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class InMemoryRateLimiter:
    """Simple 60-second sliding-window rate limiter keyed by client bucket."""

    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check(self, scope: str, client_key: str, limit: int) -> Tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        key = (scope, client_key)
        with self._lock:
            entries = self._buckets[key]
            while entries and entries[0] <= cutoff:
                entries.popleft()
            if len(entries) >= limit:
                retry_after = max(1, ceil(self.window_seconds - (now - entries[0])))
                return False, retry_after
            entries.append(now)
            return True, 0


rate_limiter = InMemoryRateLimiter(window_seconds=60)


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not settings.RATE_LIMIT_ENABLED or request.url.path == "/health":
            return await call_next(request)

        client_ip = _extract_client_ip(request)
        if request.url.path == f"{settings.API_V1_STR}/auth/login" and request.method == "POST":
            allowed, retry_after = rate_limiter.check(
                "login", client_ip, settings.LOGIN_RATE_LIMIT_PER_MINUTE
            )
        else:
            allowed, retry_after = rate_limiter.check(
                "api", client_ip, settings.RATE_LIMIT_PER_MINUTE
            )

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
