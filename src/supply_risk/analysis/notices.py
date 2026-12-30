"""Reads the delay a disruption notice states. Plain code, never a model."""

import re

_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_DELAY = re.compile(
    r"\b(?:restart|resume)\w*\b[^.]*?\b"
    rf"(\d+|{'|'.join(_NUMBERS)})\s+(day|week)s?\b",
    re.IGNORECASE,
)


def stated_days(text: str) -> int | None:
    """Return the longest time until restart that a text states, in days."""
    found = [
        _NUMBERS.get(number.lower(), 0) * scale
        if number.lower() in _NUMBERS
        else int(number) * scale
        for number, unit in _DELAY.findall(text)
        for scale in [7 if unit.lower() == "week" else 1]
    ]
    return max(found, default=None)
