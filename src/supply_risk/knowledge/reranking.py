"""Local model that scores how well a passage answers a question."""

from pathlib import Path
from typing import Protocol

from fastembed.rerank.cross_encoder import TextCrossEncoder

_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


class Reranker(Protocol):
    """Anything that can score passages against a question."""

    def score(self, question: str, passages: list[str]) -> list[float]:
        """Return one score per passage. Higher is better."""
        ...


class LocalReranker:
    """Runs a small cross-encoder on this machine."""

    def __init__(self, model_dir: Path) -> None:
        self._model = TextCrossEncoder(_MODEL, cache_dir=str(model_dir))

    def score(self, question: str, passages: list[str]) -> list[float]:
        """Return one score per passage. Higher is better."""
        return list(self._model.rerank(question, passages))
