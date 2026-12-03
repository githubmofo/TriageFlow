"""HTTP security headers and sliding-window per-IP rate limiting middleware."""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from threading import Lock

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

# shortcut: in-memory per-IP buckets; swap for Redis-backed limiter across multi-worker pods.
_REQUEST_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_BUCKET_LOCK = Lock()


def reset_rate_limiter() -> None:
    """Clear rate-limit state (used by automated tests)."""
    with _BUCKET_LOCK:
        _REQUEST_BUCKETS.clear()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline OWASP security headers to every FastAPI HTTP response."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        return response


class PostRateLimitMiddleware(BaseHTTPMiddleware):
    """Bound POST bursts per client IP to block form/API spam without breaking GET reads."""

    def __init__(self, app: ASGIApp, window_seconds: int = 60, max_posts: int = 60) -> None:
        super().__init__(app)
        self.window_seconds = window_seconds
        self.default_max_posts = max_posts

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.method != "POST" or request.url.path == "/v1/telemetry/event":
            return await call_next(request)

        max_posts = int(os.getenv("RATE_LIMIT_MAX_POSTS", str(self.default_max_posts)))
        forwarded = request.headers.get("x-forwarded-for", "")
        client_ip = (
            forwarded.split(",")[0].strip()
            if forwarded
            else (request.client.host if request.client else "unknown")
        )
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with _BUCKET_LOCK:
            bucket = _REQUEST_BUCKETS[client_ip]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_posts:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Slow down and retry shortly."},
                    headers={"Retry-After": str(self.window_seconds)},
                )
            bucket.append(now)

        return await call_next(request)
