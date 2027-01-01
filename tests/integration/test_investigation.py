"""Tests for the workflow, its outcomes and who may see a report."""

import json
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pytest
from conftest import LoginHeaders
from fake_agents import IdleAgents, ScriptedAgents
from fastapi.testclient import TestClient
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.errors import InsufficientPrivilege
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from supply_risk.access.models import Role, UserContext
from supply_risk.config import GraphSettings
from supply_risk.database.checkpoints import checkpoint_pool
from supply_risk.database.session import user_session
from supply_risk.database.usage import record_call
from supply_risk.graph.connect import create_driver
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.investigation.factory import create_investigations
from supply_risk.investigation.models import Disruption, Kind, Mode, Plan, Task
from supply_risk.investigation.service import (
    InvestigationService,
    NotAwaitingApprovalError,
)
from supply_risk.investigation.streaming import stream_investigation
from supply_risk.investigation.tools import Toolbox
from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import ProviderReply, Tier
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel
from supply_risk.mcp_servers.client import McpGateway, Server
from supply_risk.mcp_servers.factory import server_factory

Factory = Callable[[ScriptedAgents], InvestigationService]


@pytest.fixture(scope="module")
def build_service(
    pool: ConnectionPool,
    client: TestClient,
    build_settings: object,
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[Factory]:
    """Return a function that builds the service around a fake model."""
    settings = GraphSettings(graph_namespace="test:")

    def make_model(provider: ScriptedAgents, folder: Path) -> LanguageModel:
        """Wrap a fake provider."""
        return LanguageModel(
            provider=provider,
            models={tier: "fake" for tier in Tier},
            limiters={tier: RateLimiter(60_000) for tier in Tier},
            replay=ReplayStore(folder),
            recorder=lambda tenant, record: record_call(pool, tenant, record),
        )

    with (
        create_driver(settings) as driver,
        checkpoint_pool(pool.conninfo) as saved,
    ):
        saved.open()
        store = GraphStore(driver, settings.graph_namespace)
        store.create_constraints()
        indexer = GraphIndexer(
            pool,
            store,
            make_model(ScriptedAgents(), tmp_path_factory.mktemp("index")),
        )
        indexer.rebuild("orvane")

        def make(provider: ScriptedAgents) -> InvestigationService:
            """Build one service with an empty reply folder."""
            return create_investigations(
                pool,
                GraphService(pool, store),
                client.app.state.search,
                make_model(provider, tmp_path_factory.mktemp("replies")),
                PostgresSaver(saved),
            )

        yield make
        store.clear("orvane")


@pytest.fixture(scope="module")
def service(build_service: Factory) -> InvestigationService:
    """Return a service with well behaved agents."""
    return build_service(ScriptedAgents())


def user(role: Role, tenant_id: str = "orvane") -> UserContext:
    """Create a user."""
    return UserContext(f"{role}@{tenant_id}.example", tenant_id, role)


def disruption(company: str, days: int) -> Disruption:
    """Create a disruption on the scenario date."""
    return Disruption(company=company, duration_days=days, as_of=date(2024, 4, 3))


EASTCLIFF = disruption("Eastcliff Substrates", 21)


@pytest.mark.parametrize("mode", list(Mode))
def test_shared_sub_supplier_rejects_the_backup(
    service: InvestigationService, mode: Mode
) -> None:
    """The backup fails with the main supplier, so the third one is chosen."""
    report = service.start(user(Role.OPERATIONS_MANAGER), EASTCLIFF, mode).report
    assert report["outcome"] == "act"
    assert report["recommended_parts"] == ["HP-1"]
    assert "disrupted" in report["rejected_parts"]["LP-1"][0]
    assert report["stock"]["CMP-P1"]["days_cover"] == 7


def test_outcomes_take_different_paths(service: InvestigationService) -> None:
    """Sourcing runs only when stock is short."""
    buyer = user(Role.OPERATIONS_MANAGER)
    covered = service.start(buyer, disruption("Corvid Power Cells", 14)).report
    short = service.start(buyer, disruption("Corvid Power Cells", 42)).report
    assert covered["outcome"] == "monitor"
    assert short["outcome"] == "needs_information"
    assert "sourcing" not in {item["agent"] for item in covered["trace"]}
    assert "sourcing" in {item["agent"] for item in short["trace"]}


def test_findings_need_real_evidence(service: InvestigationService) -> None:
    """A finding citing a call that never happened is dropped."""
    report = service.start(user(Role.OPERATIONS_MANAGER), EASTCLIFF).report
    assert report["findings"]
    assert "Invented" not in {item["statement"] for item in report["findings"]}


def test_planner_report_has_no_customer_data(service: InvestigationService) -> None:
    """A role without access gets a fixed notice and no orders."""
    report = service.start(user(Role.LOGISTICS_PLANNER), EASTCLIFF).report
    text = str(report)
    assert "CO-100" not in text
    assert "142.00" not in text
    assert "Customer impact is not assessed for this role." in report["not_assessed"]


def test_idle_agents_cannot_produce_an_outcome(build_service: Factory) -> None:
    """A round that finds nothing new ends the investigation."""
    idle = build_service(IdleAgents())
    report = idle.start(user(Role.OPERATIONS_MANAGER), EASTCLIFF).report
    assert report["outcome"] == "needs_information"
    assert report["rounds"] == 2
    assert report["open_questions"]


class ForgetfulAgent(ScriptedAgents):
    """A single agent that finishes too early the first time."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Skip every check until told what is missing."""
        if "Your task: Investigate\n" in prompt:
            return IdleAgents().generate(model, system, prompt, schema)
        return super().generate(model, system, prompt, schema)


def test_single_agent_is_told_what_is_missing(build_service: Factory) -> None:
    """The baseline gets the same code checks, so the comparison is fair."""
    service = build_service(ForgetfulAgent())
    buyer = user(Role.OPERATIONS_MANAGER)
    report = service.start(buyer, EASTCLIFF, Mode.SINGLE_AGENT).report
    assert report["rounds"] == 2
    assert report["outcome"] == "act"


def test_part_codes_and_components_are_not_confused(
    pool: ConnectionPool, service: InvestigationService
) -> None:
    """A wrong kind of ID never reads as no stock or no substitutes."""
    tools = Toolbox(pool, Mock(), Mock())
    buyer = user(Role.OPERATIONS_MANAGER)

    by_part = tools.stock_cover(buyer, EASTCLIFF, "CB-7")
    assert by_part.facts["stock"]["CMP-BAT"]["days_cover"] == 30
    component = tools.find_substitutes(buyer, EASTCLIFF, "CMP-P1")
    assert "KP-1" in component.text
    assert not component.facts
    unknown = tools.stock_cover(buyer, EASTCLIFF, "XYZ")
    assert "nothing was checked" in unknown.text


class EagerPlanner(ScriptedAgents):
    """An orchestrator that always asks for sourcing."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Add a sourcing task to every plan."""
        reply = super().generate(model, system, prompt, schema)
        if schema is not Plan:
            return reply
        plan = Plan.model_validate_json(reply.text)
        plan.tasks.append(Task(agent="sourcing", question="Replace it", reason="x"))
        return ProviderReply(plan.model_dump_json(), 10, 10)


def test_sourcing_waits_for_a_confirmed_shortage(build_service: Factory) -> None:
    """Code drops sourcing tasks while stock is sufficient."""
    service = build_service(EagerPlanner())
    buyer = user(Role.OPERATIONS_MANAGER)
    report = service.start(buyer, disruption("Corvid Power Cells", 14)).report
    assert report["outcome"] == "monitor"
    assert "sourcing" not in {item["agent"] for item in report["trace"]}


@pytest.mark.parametrize("mode", list(Mode))
def test_conflicting_notices_show_both_cases(
    service: InvestigationService, mode: Mode
) -> None:
    """One week means wait, three weeks means a shortage."""
    buyer = user(Role.OPERATIONS_MANAGER)
    report = service.start(buyer, disruption("Aveline Displays", 7), mode).report
    assert report["outcome"] == "needs_information"
    cases = {case["days"]: case for case in report["duration_cases"]}
    assert cases[7]["outcome"] == "monitor"
    assert cases[21]["sources"] == ["ORV-NOT-022"]


def test_only_the_owner_reads_and_decides(service: InvestigationService) -> None:
    """Another role or company cannot touch an investigation."""
    owner = user(Role.OPERATIONS_MANAGER)
    item = service.start(owner, EASTCLIFF)
    others = [
        user(Role.LOGISTICS_PLANNER),
        user(Role.OPERATIONS_MANAGER, "tessmark"),
    ]
    for other in others:
        assert service.read(other, item.id) is None
        with pytest.raises(NotAwaitingApprovalError):
            service.decide(other, item.id, True, "")

    decided = service.decide(owner, item.id, True, "Order HP-1")
    assert decided.status == "approved"
    assert decided.report["decision"]["note"] == "Order HP-1"
    assert service.read(owner, item.id) == decided
    with pytest.raises(NotAwaitingApprovalError):
        service.decide(owner, item.id, False, "")


def test_endpoint_needs_a_model(client: TestClient, login: LoginHeaders) -> None:
    """Without a key the API says so instead of failing."""
    headers = login("orvane", Role.OPERATIONS_MANAGER)
    body = {"company": "Eastcliff", "duration_days": 21, "as_of": "2024-04-03"}
    response = client.post("/investigations", json=body, headers=headers)
    assert response.status_code == 503


def test_proposed_note_waits_for_a_person(
    service: InvestigationService,
    pool: ConnectionPool,
    client: TestClient,
    login: LoginHeaders,
) -> None:
    """A tool can propose a note, only the owner's API call can approve it."""
    owner = UserContext(
        "operations_manager@orvane.example", "orvane", Role.OPERATIONS_MANAGER
    )
    item = service.start(owner, EASTCLIFF)
    factory = server_factory(pool, Mock(), Mock(), Mock())
    arguments = {"investigation_id": item.id, "note": "Call Halvorsen"}

    def propose(who: UserContext) -> str:
        """Add a note through MCP as one user."""
        result = McpGateway(factory).call(
            who, Server.KNOWLEDGE, "add_investigation_note", arguments
        )
        return result.text

    assert "not found" in propose(user(Role.LOGISTICS_PLANNER))
    assert "waiting for approval" in propose(owner)

    path = f"/investigations/{item.id}/notes"
    headers = login("orvane", Role.OPERATIONS_MANAGER)
    [note] = client.get(path, headers=headers).json()
    assert note["status"] == "pending"

    others = login("orvane", Role.LOGISTICS_PLANNER)
    decision = f"{path}/{note['id']}/decision"
    assert client.get(path, headers=others).json() == []
    body = {"approved": True}
    assert client.post(decision, json=body, headers=others).status_code == 404
    assert client.post(decision, json=body, headers=headers).status_code == 204
    assert client.get(path, headers=headers).json()[0]["status"] == "approved"
    assert client.post(decision, json=body, headers=headers).status_code == 404


def test_application_cannot_insert_an_approved_note(pool: ConnectionPool) -> None:
    """The database itself keeps new notes pending."""
    who = user(Role.OPERATIONS_MANAGER)
    statement = (
        "INSERT INTO investigation_notes (investigation_id, tenant_id, user_email, "
        "role, note, status) VALUES ('x', 'orvane', 'a', 'b', 'c', 'approved')"
    )
    with pytest.raises(InsufficientPrivilege), user_session(pool, who) as conn:
        conn.execute(statement)


def test_model_calls_carry_the_investigation_id(
    build_service: Factory, pool: ConnectionPool
) -> None:
    """Cost can be shown per investigation, including parallel agents."""
    item = build_service(ScriptedAgents()).start(
        user(Role.OPERATIONS_MANAGER), EASTCLIFF
    )
    with user_session(pool, user(Role.ADMINISTRATOR)) as conn:
        row = conn.execute(
            "SELECT count(*), count(DISTINCT purpose) FROM llm_calls "
            "WHERE request_id = %s",
            [item.id],
        ).fetchone()
    assert row
    assert row[0] == item.report["model_calls"]
    assert row[1] > 2


def test_progress_is_streamed_and_listed(service: InvestigationService) -> None:
    """A screen hears each step and can find the report afterwards."""
    owner = user(Role.OPERATIONS_MANAGER)
    lines = stream_investigation(service, owner, EASTCLIFF, Mode.MULTI_AGENT)
    events = [json.loads(line) for line in lines]
    kinds = [event["type"] for event in events]
    assert kinds[0] == "plan" and kinds[-1] == "done"
    assert {"agent", "review"} <= set(kinds)

    newest = service.list_recent(owner)[0]
    assert newest.id == events[-1]["id"]
    assert newest.company == "Eastcliff Substrates"
    assert newest.outcome == "act"
    assert service.list_recent(user(Role.LOGISTICS_PLANNER, "tessmark")) == []


@pytest.mark.parametrize("mode", list(Mode))
def test_closed_port_is_rerouted_not_resourced(
    service: InvestigationService, mode: Mode
) -> None:
    """Goods already shipped need another route, not another supplier."""
    closed = Disruption(
        kind=Kind.PORT,
        company="Port of Kaohsiung",
        duration_days=7,
        as_of=date(2024, 7, 24),
    )
    report = service.start(user(Role.OPERATIONS_MANAGER), closed, mode).report
    assert report["outcome"] == "act"
    assert report["recommended_parts"] == ["FR-101"]
    assert report["freight"][0]["via"] == "Taoyuan airport"
    assert report["freight"][0]["gap_days"] == 0
    assert "sourcing" not in {item["agent"] for item in report["trace"]}


def test_expired_certificate_does_not_qualify(service: InvestigationService) -> None:
    """The only replacement is rejected once its certificate has run out."""
    buyer = user(Role.OPERATIONS_MANAGER)
    report = service.start(buyer, disruption("Bexley Hinges", 28)).report
    assert report["outcome"] == "needs_information"
    assert "no contract or certificate" in report["rejected_parts"]["CJ-8"]


def test_supplier_still_working_is_only_monitored(
    service: InvestigationService,
) -> None:
    """A notice that work continues overrides short stock."""
    buyer = user(Role.OPERATIONS_MANAGER)
    report = service.start(buyer, disruption("Quillon Connectors", 14)).report
    assert report["outcome"] == "monitor"


def test_shipments_stay_inside_their_company(pool: ConnectionPool) -> None:
    """The other tenant sees no shipments or shipping options."""
    tools = Toolbox(pool, Mock(), Mock())
    outsider = user(Role.OPERATIONS_MANAGER, "tessmark")
    found = tools.find_shipments(outsider, EASTCLIFF, "Port of Kaohsiung")
    assert found.facts == {"shipments": {}}
    own = tools.shipping_options(outsider, EASTCLIFF, "SHP-7001").facts
    assert [item["via"] for item in own["freight"]["SHP-7001"]] == ["Port Klang"]
    other = tools.shipping_options(outsider, EASTCLIFF, "SHP-7002")
    assert "nothing was checked" in other.text
