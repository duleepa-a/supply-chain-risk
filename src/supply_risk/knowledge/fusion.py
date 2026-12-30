"""Merges ranked result lists with reciprocal rank fusion."""

from collections.abc import Hashable, Sequence

_K = 60


def fuse[T: Hashable](rankings: Sequence[Sequence[T]]) -> list[T]:
    """Return all items, favouring those ranked high in several lists."""
    scores: dict[T, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (_K + rank)
    return sorted(scores, key=lambda item: scores[item], reverse=True)
