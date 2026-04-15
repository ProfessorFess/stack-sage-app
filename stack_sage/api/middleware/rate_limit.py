"""
Token-bucket rate limiter per user_id.
In-memory for development; swappable to Redis-backed for production.

Limits apply only to authenticated endpoints (user_id in request.state).
"""
import time
from collections import defaultdict
from threading import Lock

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from stack_sage.config import get_settings

_buckets: dict[str, tuple[float, float]] = defaultdict(lambda: (0.0, 0.0))
_lock = Lock()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # Only apply to /chat endpoints
        if not request.url.path.startswith("/chat"):
            return await call_next(request)

        user_id = getattr(request.state, "user_id", None)
        if user_id is None:
            return await call_next(request)

        settings = get_settings()
        rate = settings.RATE_LIMIT_REQUESTS_PER_MINUTE / 60.0  # tokens per second
        capacity = float(settings.RATE_LIMIT_REQUESTS_PER_MINUTE)
        now = time.monotonic()

        with _lock:
            tokens, last_refill = _buckets[str(user_id)]
            elapsed = now - last_refill
            tokens = min(capacity, tokens + elapsed * rate)

            if tokens < 1.0:
                _buckets[str(user_id)] = (tokens, now)
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please slow down."},
                    headers={"Retry-After": str(int(1.0 / rate))},
                )

            _buckets[str(user_id)] = (tokens - 1.0, now)

        return await call_next(request)
