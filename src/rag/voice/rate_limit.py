"""Per-user sliding window rate limiter for voice endpoints."""

import time
from collections import defaultdict

from fastapi import Depends, HTTPException, status

from rag.auth import get_current_user
from rag.config import settings


class _SlidingWindowLimiter:
    """In-memory sliding window rate limiter."""

    def __init__(self):
        self._requests: dict[str, list[float]] = defaultdict(list)

    def check(self, user: str, window_seconds: int, max_requests: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        # Prune old entries
        self._requests[user] = [
            t for t in self._requests[user] if t > cutoff
        ]
        return len(self._requests[user]) < max_requests

    def record(self, user: str) -> None:
        self._requests[user].append(time.time())


_limiter = _SlidingWindowLimiter()


def voice_rate_limit(current_user: str = Depends(get_current_user)) -> str:
    """FastAPI dependency: checks rate limits and returns the current username."""
    # Check per-minute limit
    if not _limiter.check(current_user, 60, settings.voice_rate_limit_per_minute):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {settings.voice_rate_limit_per_minute} requests/minute",
        )
    # Check per-hour limit
    if not _limiter.check(current_user, 3600, settings.voice_rate_limit_per_hour):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {settings.voice_rate_limit_per_hour} requests/hour",
        )
    _limiter.record(current_user)
    return current_user
