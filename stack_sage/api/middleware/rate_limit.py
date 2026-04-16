"""
Token-bucket rate limiter per user_id.
In-memory for development; swappable to Redis-backed for production.

Limits apply only to /chat endpoints.

Uses a pure ASGI middleware (not BaseHTTPMiddleware) to avoid buffering
StreamingResponse bodies, which breaks SSE.
"""
import time
from collections import defaultdict
from threading import Lock

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from stack_sage.config import get_settings

_buckets: dict[str, tuple[float, float]] = defaultdict(lambda: (0.0, 0.0))
_lock = Lock()


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if not path.startswith("/chat"):
            await self.app(scope, receive, send)
            return

        # user_id would need to be set on scope["state"] by an auth middleware;
        # for now the rate limiter is wired but not yet connected to a user identity.
        user_id = None
        if user_id is None:
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        rate = settings.RATE_LIMIT_REQUESTS_PER_MINUTE / 60.0
        capacity = float(settings.RATE_LIMIT_REQUESTS_PER_MINUTE)
        now = time.monotonic()

        with _lock:
            tokens, last_refill = _buckets[str(user_id)]
            elapsed = now - last_refill
            tokens = min(capacity, tokens + elapsed * rate)

            if tokens < 1.0:
                _buckets[str(user_id)] = (tokens, now)
                response = JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please slow down."},
                    headers={"Retry-After": str(int(1.0 / rate))},
                )
                await response(scope, receive, send)
                return

            _buckets[str(user_id)] = (tokens - 1.0, now)

        await self.app(scope, receive, send)
