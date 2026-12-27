"""Small in-memory limiter protecting the AI quota of a public demo (single process only)."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import get_settings


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        if len(self._hits) > 5000:
            self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v and now - v[-1] < window_seconds})
        hits = self._hits[key]
        while hits and now - hits[0] >= window_seconds:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        return True


_per_client = SlidingWindow()
_overall = SlidingWindow()


def demo_limit_reached(client: str) -> str | None:
    """Count one AI request for ``client``. Returns the message to show once a limit is reached."""
    settings = get_settings()
    if not settings.demo_mode:
        return None
    if not _per_client.allow(client, settings.demo_requests_per_10_min, 600):
        return "Demo limit reached. Please try again in a few minutes."
    if not _overall.allow("all", settings.demo_requests_per_day, 86400):
        return "The demo has reached its daily limit. Please come back tomorrow."
    return None


def limit_ai_usage(request: Request) -> None:
    """Dependency for routes that may call a paid or quota-limited model."""
    if request.method == "GET":
        return
    message = demo_limit_reached(request.client.host if request.client else "unknown")
    if message:
        raise HTTPException(status_code=429, detail=message)
