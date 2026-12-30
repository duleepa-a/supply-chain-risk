"""Answers a question: cache, then search, then the model the router picks."""

import time
from dataclasses import dataclass
from uuid import uuid4

from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.answers.models import Answer, CacheStatus, Reply
from supply_risk.answers.routing import choose_tier
from supply_risk.answers.writer import write_reply
from supply_risk.caching import store
from supply_risk.caching.signature import mentioned_names, signature
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.knowledge.embeddings import Embedder
from supply_risk.knowledge.models import Passage
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.context import request_scope
from supply_risk.llm.models import LlmError, Tier
from supply_risk.llm.service import LanguageModel
from supply_risk.operations import catalog

PASSAGES = 6
UNSUPPORTED = "No answer could be supported by the documents."


@dataclass(slots=True)
class _Outcome:
    """A reply and how it was produced."""

    reply: Reply
    tier: Tier
    escalated: bool = False
    waited_ms: int = 0


class AnswerService:
    """Answers questions from documents for one user at a time."""

    def __init__(
        self,
        pool: ConnectionPool,
        search: SearchService,
        embedder: Embedder,
        model: LanguageModel,
        threshold: float,
        cache_enabled: bool = True,
    ) -> None:
        self._pool = pool
        self._search = search
        self._embedder = embedder
        self._model = model
        self._threshold = threshold
        self._cache_enabled = cache_enabled

    def ask(self, user: UserContext, question: str) -> Answer:
        """Return a cited answer, reusing one only when it is safe."""
        started = time.perf_counter()
        request_id = f"ASK-{uuid4().hex[:12].upper()}"
        vector = self._embedder.embed_query(question)
        with user_session(self._pool, user) as conn:
            suppliers = {site.name for site in catalog.supplier_sites(conn)}
            documents = store.fingerprint(conn)
            about = signature(question, suppliers) if self._cache_enabled else None
            saved = about and store.find(
                conn, about, documents, vector, self._threshold
            )
            if saved:
                answer = Answer(**saved, cache=CacheStatus.HIT)
                detail = {"question": question, "chunks": answer.citations}
                audit.record(conn, user, "cached_answer", detail)
                _log(conn, user, request_id, answer, started, 0)
                return answer

        passages = self._search.search(user, question, PASSAGES)
        parts = mentioned_names(question, suppliers)
        subjects = {name.casefold().split()[0] for name in suppliers} & parts
        with request_scope(request_id):
            outcome = self._write(user, question, passages, subjects)

        reply = outcome.reply
        answer = Answer(
            answered=reply.answered,
            answer=reply.answer,
            citations=reply.citations,
            cache=CacheStatus.MISS if about else CacheStatus.NOT_CACHEABLE,
            tier=outcome.tier,
            escalated=outcome.escalated,
        )
        with user_session(self._pool, user) as conn:
            if about and answer.answered:
                content = reply.model_dump()
                store.save(conn, user.tenant_id, about, documents, vector, content)
            _log(conn, user, request_id, answer, started, outcome.waited_ms)
        return answer

    def _write(
        self,
        user: UserContext,
        question: str,
        passages: list[Passage],
        subjects: set[str],
    ) -> _Outcome:
        """Use the routed model, and try the other one if it fails.

        A failed small model escalates. An unavailable large model, which has
        a small daily quota, falls back.
        """
        first = choose_tier(question, subjects)
        second = Tier.LARGE if first is Tier.SMALL else Tier.SMALL
        for tier in (first, second):
            try:
                reply, record = write_reply(
                    self._model, user.tenant_id, question, passages, tier
                )
            except LlmError:
                continue
            escalated = tier is Tier.LARGE and first is Tier.SMALL
            return _Outcome(reply, tier, escalated, record.waited_ms)
        unsupported = Reply(answered=False, answer=UNSUPPORTED, citations=[])
        return _Outcome(unsupported, second, first is Tier.SMALL)


def _log(
    conn: Connection,
    user: UserContext,
    request_id: str,
    answer: Answer,
    started: float,
    waited_ms: int,
) -> None:
    """Record how a question was served, without its text."""
    conn.execute(
        "INSERT INTO answer_requests (request_id, tenant_id, cache, tier, "
        "escalated, latency_ms, waited_ms) VALUES (%s, %s, %s, %s, %s, %s, %s)",
        [
            request_id,
            user.tenant_id,
            answer.cache.value,
            answer.tier,
            answer.escalated,
            round((time.perf_counter() - started) * 1000),
            waited_ms,
        ],
    )
