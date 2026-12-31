"""Simple sliding-window rate limiter for auth and AI chat endpoints.

NOTE: Works accurately for a single backend process. For multi-replica cloud
deployments, swap the backing store with Redis using the same interface.
"""

import time
from collections import defaultdict, deque

from app.core.exceptions import RateLimitError


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise RateLimitError(
                f"Too many requests. Please wait up to {self.window_seconds} seconds."
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()
