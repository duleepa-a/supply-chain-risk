"""Leak tests for the MCP servers, run through both kinds of client.

The app talks to the servers in this process. Claude Desktop starts them as
separate programs and sends a token. Both must protect the data equally.
"""

import os
import sys
from collections.abc import Callable, Iterator
from datetime import timedelta
from functools import partial
from typing import Any

import anyio
import pytest
from conftest import TEST_DATABASE
from fake_agents import ScriptedAgents
from fastapi.testclient import TestClient
from mcp import Client, StdioServerParameters
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.access.tokens import create_token
from supply_risk.config import ApiSettings, GraphSettings
from supply_risk.graph.connect import create_driver
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import Tier
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel
from supply_risk.mcp_servers.client import McpGateway, Server, ToolCallError
from supply_risk.mcp_servers.factory import server_factory
from supply_risk.world.feeds import EventFeeds

Call = tuple[str, dict[str, Any]]
Run = Callable[[UserContext, Server, list[Call]], str]

ORVANE_CALLS: dict[Server, list[Call]] = {
    Server.OPERATIONS: [
        ("get_orders_at_risk", {"item": "CMP-P1"}),
        ("get_stock", {"item": "KP-1", "as_of": "2024-04-03"}),
        ("list_suppliers", {}),
    ],
    Server.KNOWLEDGE: [
        ("search_documents", {"question": "Kestrel unit price and penalty"}),
        ("trace_impact", {"company": "Eastcliff Substrates"}),
        ("check_candidate", {"part": "LP-1"}),
        ("read_notices", {"company": "Eastcliff Substrates"}),
    ],
}


@pytest.fixture(scope="module")
def graph(
    pool: ConnectionPool,
    client: TestClient,
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[GraphService]:
    """Build the test graph."""
    settings = GraphSettings(graph_namespace="test:")
    with create_driver(settings) as driver:
        store = GraphStore(driver, settings.graph_namespace)
        store.create_constraints()
        model = LanguageModel(
            provider=ScriptedAgents(),
            models={tier: "fake" for tier in Tier},
            limiters={tier: RateLimiter(60_000) for tier in Tier},
            replay=ReplayStore(tmp_path_factory.mktemp("mcp")),
            recorder=lambda tenant, record: None,
        )
        GraphIndexer(pool, store, model).rebuild("orvane")
        yield GraphService(pool, store)
        store.clear("orvane")


def user(role: Role, tenant_id: str = "orvane") -> UserContext:
    """Create a demo user."""
    return UserContext(f"{role}@{tenant_id}.example", tenant_id, role)


@pytest.fixture(params=["app", "desktop"])
def run(
    request: pytest.FixtureRequest,
    pool: ConnectionPool,
    client: TestClient,
    graph: GraphService,
) -> Run:
    """Return a function that makes calls as a user and returns all the text."""

    def in_process(who: UserContext, server: Server, calls: list[Call]) -> str:
        """Call the way the app does."""
        factory = server_factory(pool, graph, client.app.state.search, EventFeeds())
        gateway = McpGateway(factory)
        return "\n".join(
            gateway.call(who, server, tool, arguments).text for tool, arguments in calls
        )

    def over_stdio(who: UserContext, server: Server, calls: list[Call]) -> str:
        """Call the way Claude Desktop does."""
        settings = ApiSettings()  # type: ignore[call-arg]
        token = create_token(
            who, settings.jwt_secret.get_secret_value(), timedelta(minutes=5)
        )
        return anyio.run(partial(_stdio_calls, token, server, calls))

    return in_process if request.param == "app" else over_stdio


async def _stdio_calls(token: str, server: Server, calls: list[Call]) -> str:
    """Start a server process and call its tools."""
    env = os.environ | {
        "SUPPLY_RISK_TOKEN": token,
        "SUPPLY_RISK_DB_NAME": TEST_DATABASE,
        "SUPPLY_RISK_GRAPH_NAMESPACE": "test:",
    }
    command = StdioServerParameters(
        command=sys.executable,
        args=["-m", "supply_risk.mcp_servers", server.value],
        env=env,
    )
    async with Client(command) as session:
        results = [await session.call_tool(tool, args) for tool, args in calls]
    return "\n".join(item.text for result in results for item in result.content)


def everything(run: Run, who: UserContext) -> str:
    """Return the text of every read tool for one user."""
    return "\n".join(run(who, server, calls) for server, calls in ORVANE_CALLS.items())


def test_operations_manager_sees_the_data(run: Run) -> None:
    """The tools do return data, so the leak tests are meaningful."""
    text = everything(run, user(Role.OPERATIONS_MANAGER))
    for expected in ("CO-1003", "142.00", "Kestrel Semiconductors", "three weeks"):
        assert expected in text


def test_planner_gets_no_prices_or_customers(run: Run) -> None:
    """Restricted data stays hidden through every tool."""
    text = everything(run, user(Role.LOGISTICS_PLANNER))
    for secret in ("CO-100", "142.00", "Northmoor"):
        assert secret not in text


def test_another_company_sees_nothing(run: Run) -> None:
    """A second tenant cannot reach the first tenant's data."""
    text = everything(run, user(Role.OPERATIONS_MANAGER, "tessmark"))
    for secret in ("CO-100", "142.00", "Halvorsen", "Eastcliff Substrates has"):
        assert secret not in text


def test_no_tool_accepts_an_identity(
    pool: ConnectionPool, client: TestClient, graph: GraphService
) -> None:
    """Tenant and role cannot be chosen by a model."""
    factory = server_factory(pool, graph, client.app.state.search, EventFeeds())

    async def arguments() -> set[str]:
        """Collect the argument names of every tool."""
        names: set[str] = set()
        for server in Server:
            async with Client(factory(server, lambda: user(Role.ADMINISTRATOR))) as c:
                for tool in (await c.list_tools()).tools:
                    names |= set(tool.input_schema.get("properties", {}))
        return names

    forbidden = {"tenant", "tenant_id", "role", "user", "email", "token"}
    assert not anyio.run(arguments) & forbidden


@pytest.mark.parametrize("token", ["", "not-a-token", "forged", "expired"])
def test_bad_token_gets_nothing(
    client: TestClient, graph: GraphService, token: str
) -> None:
    """A missing, altered or old token is refused."""
    who = user(Role.OPERATIONS_MANAGER)
    if token == "forged":
        token = create_token(who, "another-secret-" * 3, timedelta(minutes=5))
    if token == "expired":
        settings = ApiSettings()  # type: ignore[call-arg]
        secret = settings.jwt_secret.get_secret_value()
        token = create_token(who, secret, timedelta(minutes=-1))

    calls = [("list_suppliers", {})]
    text = anyio.run(partial(_stdio_calls, token, Server.OPERATIONS, calls))
    assert "Kestrel" not in text


def test_failed_tool_call_raises(
    pool: ConnectionPool, client: TestClient, graph: GraphService
) -> None:
    """A server error is never mistaken for an answer."""
    factory = server_factory(pool, graph, client.app.state.search, EventFeeds())
    with pytest.raises(ToolCallError):
        McpGateway(factory).call(
            user(Role.OPERATIONS_MANAGER), Server.OPERATIONS, "no_such_tool", {}
        )
