"""Stops before the daily free-tier request limit is reached."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo

from supply_risk.llm.models import LlmError

_PACIFIC = ZoneInfo("America/Los_Angeles")


class QuotaExhaustedError(LlmError):
    """Raised when today's requests for a model are used up."""


def _today() -> str:
    """Return the date Gemini counts quotas by."""
    return datetime.now(_PACIFIC).date().isoformat()


class DailyQuota:
    """Counts requests per model per day in a small file."""

    def __init__(
        self, path: Path, limits: dict[str, int], today: Callable[[], str] = _today
    ) -> None:
        self._path = path
        self._limits = limits
        self._today = today
        self._lock = Lock()

    def take(self, model: str) -> None:
        """Count one request, or refuse if the limit is reached."""
        with self._lock:
            day = self._today()
            saved = {}
            if self._path.exists():
                saved = json.loads(self._path.read_text(encoding="utf-8"))
            counts = saved.get(day, {})
            limit = self._limits.get(model)
            if limit is not None and counts.get(model, 0) >= limit:
                raise QuotaExhaustedError(f"Daily limit reached for {model}")
            counts[model] = counts.get(model, 0) + 1
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps({day: counts}), encoding="utf-8")
