"""Reads how long a certificate is valid. Plain code, never a model."""

import re
from datetime import date

_UNTIL = re.compile(r"valid until (\d{4}-\d{2}-\d{2})", re.IGNORECASE)


def is_valid_on(text: str, day: date) -> bool:
    """Return whether a certificate holds on a day. No end date means it does."""
    return all(date.fromisoformat(end) >= day for end in _UNTIL.findall(text))
