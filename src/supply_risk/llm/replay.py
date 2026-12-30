"""Saves replies on disk so repeat runs use no quota."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from supply_risk.llm.models import ProviderReply


class ReplayStore:
    """One file per distinct request."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def key(self, *parts: str) -> str:
        """Return the file key for everything that shapes a reply."""
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()

    def load(self, key: str) -> ProviderReply | None:
        """Return a saved reply, if there is one."""
        path = self._folder / f"{key}.json"
        if not path.exists():
            return None
        return ProviderReply(**json.loads(path.read_text(encoding="utf-8")))

    def save(self, key: str, reply: ProviderReply) -> None:
        """Save a reply."""
        self._folder.mkdir(parents=True, exist_ok=True)
        path = self._folder / f"{key}.json"
        path.write_text(json.dumps(asdict(reply)), encoding="utf-8")
