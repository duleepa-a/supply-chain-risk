"""Hybrid search that only ever sees what the user may read."""

from enum import StrEnum

from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.knowledge import store
from supply_risk.knowledge.embeddings import Embedder
from supply_risk.knowledge.fusion import fuse
from supply_risk.knowledge.models import Passage
from supply_risk.knowledge.reranking import Reranker

CANDIDATES = 30


class SearchMode(StrEnum):
    """Which retrieval steps to use. Only evaluation changes the default."""

    KEYWORD = "keyword"
    VECTOR = "vector"
    HYBRID = "hybrid"
    RERANKED = "reranked"


class SearchService:
    """Finds passages for a user and records what was returned."""

    def __init__(
        self, pool: ConnectionPool, embedder: Embedder, reranker: Reranker
    ) -> None:
        self._pool = pool
        self._embedder = embedder
        self._reranker = reranker

    def search(
        self,
        user: UserContext,
        question: str,
        limit: int = 6,
        mode: SearchMode = SearchMode.RERANKED,
    ) -> list[Passage]:
        """Return the best permitted passages for a question."""
        vector = None
        if mode is not SearchMode.KEYWORD:
            vector = self._embedder.embed_query(question)

        with user_session(self._pool, user) as conn:
            candidates = self._retrieve(conn, question, vector, mode)

        if mode is SearchMode.RERANKED:
            candidates = self._rerank(question, candidates)
        results = candidates[:limit]

        # Logged and committed before anything is returned to the caller.
        with user_session(self._pool, user) as conn:
            detail = {"question": question, "chunks": [item.id for item in results]}
            audit.record(conn, user, "search", detail)
        return results

    def _retrieve(
        self,
        conn: Connection,
        question: str,
        vector: list[float] | None,
        mode: SearchMode,
    ) -> list[Passage]:
        """Run the keyword and vector searches the mode asks for."""
        rankings = []
        if mode is not SearchMode.VECTOR:
            rankings.append(store.keyword_search(conn, question, CANDIDATES))
        if vector is not None:
            rankings.append(store.vector_search(conn, vector, CANDIDATES))
        return fuse(rankings)[:CANDIDATES]

    def _rerank(self, question: str, passages: list[Passage]) -> list[Passage]:
        """Order passages by the reranker's score."""
        if not passages:
            return []
        texts = [f"{item.title}. {item.section}. {item.content}" for item in passages]
        scores = self._reranker.score(question, texts)
        order = sorted(range(len(passages)), key=lambda i: scores[i], reverse=True)
        return [passages[i] for i in order]
