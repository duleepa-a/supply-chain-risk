"""Matches company names written in different ways."""

import re
from difflib import SequenceMatcher

_LEGAL_SUFFIXES = {
    "ag",
    "co",
    "company",
    "corp",
    "corporation",
    "gmbh",
    "inc",
    "limited",
    "llc",
    "ltd",
    "plc",
    "sa",
}
_SIMILAR = 0.82


def normalize_name(name: str) -> str:
    """Drop case, punctuation and legal suffixes."""
    words = re.sub(r"[^\w\s]", " ", name.casefold()).split()
    while words and words[-1] in _LEGAL_SUFFIXES:
        words.pop()
    return " ".join(words)


def similar_pairs(names: list[str]) -> list[tuple[str, str]]:
    """Return different names that may be the same company.

    These are only flagged for review and are never merged.
    """
    ordered = sorted(set(names))
    return [
        (first, second)
        for index, first in enumerate(ordered)
        for second in ordered[index + 1 :]
        if SequenceMatcher(None, first, second).ratio() >= _SIMILAR
    ]
