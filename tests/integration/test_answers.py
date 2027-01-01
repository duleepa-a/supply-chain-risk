"""Tests for answering, cache isolation, escalation and usage figures."""

import re
from collections.abc import Callable
from datetime import date
from pathlib import Path

import psycopg
import pytest
from conftest import LoginHeaders
from fakes import AnswerKeyProvider
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from supply_risk.access.models import Label, Role, UserContext
from supply_risk.answers.models import CacheStatus, Reply
from supply_risk.answers.service import UNSUPPORTED, AnswerService
from supply_risk.config import BuildSettings
from supply_risk.database.metrics import usage_report
from supply_risk.database.session import user_session
from supply_risk.database.usage import record_call
from supply_risk.dataset.documents.pdf import render_pdf
from supply_risk.domain.documents import Document, DocumentCategory, Section
from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import ProviderReply, Tier
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel

QUESTION = "What are Kestrel's late-delivery penalties?"
PARAPHRASE = "What is the penalty if Kestrel delivers late?"


class Quoting(AnswerKeyProvider):
    """Answers with the first passage, and can fail for some models."""

    def __init__(self, bad_models: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.bad_models = bad_models
        self.asked: list[str] = []

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Quote the first passage, or cite nothing for a bad model."""
        self.asked.append(model)
        found = re.search(r"^\[([^\]]+)\] (.*)$", prompt, re.M)
        cited = [] if model in self.bad_models or not found else [found[1]]
        text = found[2] if found else ""
        reply = Reply(answered=True, answer=text, citations=cited)
        return ProviderReply(reply.model_dump_json(), 100, 20)


Factory = Callable[[Quoting], AnswerService]


@pytest.fixture
def build(pool: ConnectionPool, client: TestClient, tmp_path: Path) -> Factory:
    """Return a function that builds the service around a fake model."""

    def make(provider: Quoting) -> AnswerService:
        """Create a service with its own reply folder."""
        model = LanguageModel(
            provider=provider,
            models={Tier.SMALL: "small", Tier.LARGE: "large"},
            limiters={tier: RateLimiter(60_000) for tier in Tier},
            replay=ReplayStore(tmp_path),
            recorder=lambda tenant, record: record_call(pool, tenant, record),
        )
        search = client.app.state.search
        return AnswerService(pool, search, search._embedder, model, 0.8)

    return make


def user(role: Role, tenant_id: str = "orvane") -> UserContext:
    """Create a user."""
    return UserContext(f"{role}@{tenant_id}.example", tenant_id, role)


def test_paraphrase_is_served_from_cache(build: Factory) -> None:
    """A second wording costs no model call."""
    provider = Quoting()
    service = build(provider)
    buyer = user(Role.PROCUREMENT_MANAGER)
    first = service.ask(buyer, QUESTION)
    second = service.ask(buyer, PARAPHRASE)
    assert second.cache is CacheStatus.HIT
    assert second.answer == first.answer
    assert len(provider.asked) == 1


def test_cache_never_crosses_roles_or_companies(build: Factory) -> None:
    """An answer built from restricted text stays with those who may read it."""
    service = build(Quoting())
    own = service.ask(user(Role.PROCUREMENT_MANAGER), QUESTION)
    assert "percent of the order value" in own.answer

    planner = service.ask(user(Role.LOGISTICS_PLANNER), QUESTION)
    assert planner.cache is not CacheStatus.HIT
    assert "percent of the order value" not in planner.answer

    # The other company has its own contract with the same supplier.
    other = service.ask(user(Role.PROCUREMENT_MANAGER, "tessmark"), QUESTION)
    assert other.cache is not CacheStatus.HIT
    assert "6 percent" in other.answer


def test_a_new_document_invalidates_the_cache(
    build: Factory,
    client: TestClient,
    build_settings: BuildSettings,
    tmp_path: Path,
) -> None:
    """Saved answers are not reused once the documents change."""
    service = build(Quoting())
    buyer = user(Role.OPERATIONS_MANAGER)
    question = "What is the lead time of Lumora?"
    service.ask(buyer, question)
    assert service.ask(buyer, question).cache is CacheStatus.HIT

    document = Document(
        id="TMP-1",
        title="Amendment",
        category=DocumentCategory.NOTICE,
        issued_on=date(2024, 4, 1),
        sections=(Section("Change", "Lumora now needs 30 days."),),
    )
    data = render_pdf(document, tmp_path).read_bytes()
    added = client.app.state.documents.upload(
        buyer, data, "Amendment", DocumentCategory.NOTICE, Label.GENERAL
    )
    try:
        assert service.ask(buyer, question).cache is CacheStatus.MISS
    finally:
        # The test database is shared, so the upload must not stay.
        with psycopg.connect(build_settings.admin_conninfo) as conn:
            conn.execute("DELETE FROM documents WHERE id = %s", [added.id])


def test_small_model_failure_escalates(build: Factory) -> None:
    """An uncited small answer is retried once on the large model."""
    provider = Quoting(bad_models=("small",))
    answer = build(provider).ask(
        user(Role.OPERATIONS_MANAGER), "How does Halvorsen ship goods?"
    )
    assert provider.asked == ["small", "large"]
    assert answer.escalated and answer.tier is Tier.LARGE


def test_unsupported_answers_are_withheld(build: Factory) -> None:
    """If neither model can cite, no answer is given or saved."""
    service = build(Quoting(bad_models=("small", "large")))
    buyer = user(Role.OPERATIONS_MANAGER)
    question = "Which firmware does HP-1 need?"
    assert service.ask(buyer, question).answer == UNSUPPORTED
    assert service.ask(buyer, question).cache is CacheStatus.MISS


def test_usage_figures_are_for_administrators(
    build: Factory,
    pool: ConnectionPool,
    client: TestClient,
    login: LoginHeaders,
) -> None:
    """Cost and hit rate are recorded per request."""
    service = build(Quoting())
    buyer = user(Role.OPERATIONS_MANAGER)
    service.ask(buyer, "What is the unit price of CB-7?")
    service.ask(buyer, "How much does CB-7 cost?")
    with user_session(pool, user(Role.ADMINISTRATOR)) as conn:
        report = usage_report(conn)
    assert report["cache_hit_rate"] > 0
    assert any(row["request_id"].startswith("ASK-") for row in report["by_request"])

    for role, expected in ((Role.ADMINISTRATOR, 200), (Role.OPERATIONS_MANAGER, 403)):
        response = client.get("/metrics", headers=login("orvane", role))
        assert response.status_code == expected
    with user_session(pool, buyer) as conn:
        assert usage_report(conn)["by_purpose"] == []


def test_asking_needs_a_model(client: TestClient, login: LoginHeaders) -> None:
    """Without a key the API says so."""
    headers = login("orvane", Role.OPERATIONS_MANAGER)
    body = {"question": QUESTION}
    assert client.post("/ask", json=body, headers=headers).status_code == 503
    assert client.get("/dashboard").status_code == 200
