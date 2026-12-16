import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from app.core.exceptions import AppError


class SlidingWindowRateLimiter:
    """Limitador de tasa por ventana deslizante en memoria para rutas sensibles."""

    def __init__(self, max_requests: int, window_seconds: int, error_message: str) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.error_message = error_message
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise AppError(429, self.error_message)
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_rate_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=15 * 60,
    error_message="Demasiados intentos de inicio de sesión. Intenta nuevamente en unos minutos.",
)

code_validation_rate_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=15 * 60,
    error_message="Demasiadas validaciones de código. Intenta nuevamente en unos minutos.",
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


async def enforce_login_rate_limit(request: Request) -> None:
    login_rate_limiter.check(_client_ip(request))


async def enforce_code_validation_rate_limit(request: Request) -> None:
    code_validation_rate_limiter.check(_client_ip(request))
