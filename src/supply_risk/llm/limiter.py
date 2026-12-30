"""Spaces out requests to stay inside a per-minute quota."""

import time
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    """Allows a fixed number of requests per minute, evenly spread."""

    def __init__(
        self,
        per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval = 60 / per_minute
        self._clock = clock
        self._sleep = sleep
        self._next_at = 0.0
        self._lock = Lock()

    def wait(self) -> float:
        """Block until a request is allowed and return the seconds waited."""
        with self._lock:
            now = self._clock()
            delay = max(0.0, self._next_at - now)
            self._next_at = now + delay + self._interval
        if delay:
            self._sleep(delay)
        return delay
