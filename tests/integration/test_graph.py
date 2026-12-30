"""Tests for dependency tracing and its permissions."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import LoginHeaders
from fakes import AnswerKeyProvider
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.config import GraphSettings
from supply_risk.database.usage import record_call
from supply_risk.graph.connect import create_driver
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import Tier
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel

ORDERS = ["CO-1001", "CO-1002", "CO-1003", "CO-1004"]
EASTCLIFF = "Eastcliff Substrates"


@pytest.fixture(scope="module")
def graph(
    pool: ConnectionPool,
    build_settings: object,
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[GraphService]:
    """Build a test graph for both tenants."""
    settings = GraphSettings(graph_namespace="test:")
    folder: Path = tmp_path_factory.mktemp("replies")
    model = LanguageModel(
        provider=AnswerKeyProvider(),
        models={tier: "fake" for tier in Tier},
        limiters={tier: RateLimiter(60_000) for tier in Tier},
        replay=ReplayStore(folder),
        recorder=lambda tenant, record: record_call(pool, tenant, record),
    )
    with create_driver(settings) as driver:
        store = GraphStore(driver, settings.graph_namespace)
        store.create_constraints()
        indexer = GraphIndexer(pool, store, model)
        for tenant_id in ("orvane", "tessmark"):
            indexer.rebuild(tenant_id)
        yield GraphService(pool, store)
        for tenant_id in ("orvane", "tessmark"):
            store.clear(tenant_id)


def user(tenant_id: str, role: Role) -> UserContext:
    """Create a user for one tenant and role."""
    return UserContext(f"{role}@{tenant_id}.example", tenant_id, role)


def test_shared_sub_supplier_is_found(graph: GraphService) -> None:
    """Main and backup parts both depend on the same company."""
    impact = graph.impact(user("orvane", Role.OPERATIONS_MANAGER), EASTCLIFF)
    assert impact.supplier_parts == ["KP-1", "LP-1"]
    assert impact.products == ["Orvane Pro 14"]
    assert impact.customer_orders == ORDERS
    assert not impact.truncated


def test_every_document_link_has_evidence(graph: GraphService) -> None:
    """The path shows which sentence proves each hidden step."""
    impact = graph.impact(user("orvane", Role.OPERATIONS_MANAGER), EASTCLIFF)
    proofs = {edge.chunk_id for path in impact.paths for edge in path.edges}
    assert proofs - {None} == {"ORV-AUD-001#1", "ORV-AUD-002#1"}


@pytest.mark.parametrize("role", list(Role))
def test_orders_appear_only_for_permitted_roles(
    graph: GraphService, role: Role
) -> None:
    """Customer orders are hidden from roles that may not see them."""
    impact = graph.impact(user("orvane", role), EASTCLIFF)
    sees_orders = role in (Role.OPERATIONS_MANAGER, Role.SALES_MANAGER)
    assert impact.customer_orders == (ORDERS if sees_orders else [])
    assert impact.supplier_parts == ["KP-1", "LP-1"]


def test_other_tenant_sees_nothing(graph: GraphService) -> None:
    """One company's dependencies are invisible to another."""
    other = user("tessmark", Role.OPERATIONS_MANAGER)
    assert graph.impact(other, EASTCLIFF).paths == []
    shared = graph.impact(other, "Kestrel Semiconductors")
    assert shared.supplier_parts == ["KC-3"]


def test_substitutes_come_from_the_engineering_note(graph: GraphService) -> None:
    """Approved replacements are read from documents."""
    buyer = user("orvane", Role.PROCUREMENT_MANAGER)
    assert graph.substitutes(buyer, "KP-1") == ["HP-1", "LP-1"]


def test_impact_endpoint(
    graph: GraphService, client: TestClient, login: LoginHeaders
) -> None:
    """The API applies the caller's role."""
    headers = login("orvane", Role.LOGISTICS_PLANNER)
    params = {"company": "eastcliff substrates co., ltd."}
    body = client.get("/graph/impact", params=params, headers=headers).json()
    assert body["supplier_parts"] == ["KP-1", "LP-1"]
    assert body["customer_orders"] == []
    assert client.get("/graph/impact", params=params).status_code == 401
