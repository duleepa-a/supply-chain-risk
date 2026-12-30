"""Local model that turns text into vectors."""

from pathlib import Path
from typing import Protocol

from fastembed import TextEmbedding

_MODEL = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    """Anything that can embed passages and questions."""

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per passage."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Return the vector of a question."""
        ...


class LocalEmbedder:
    """Runs a small embedding model on this machine."""

    def __init__(self, model_dir: Path) -> None:
        self._model = TextEmbedding(_MODEL, cache_dir=str(model_dir))

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per passage."""
        return [vector.tolist() for vector in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        """Return the vector of a question."""
        vector: list[float] = next(iter(self._model.query_embed(text))).tolist()
        return vector
