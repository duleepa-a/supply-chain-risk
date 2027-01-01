"""What agents can do: a client of the MCP servers.

The servers hold the tools and check permissions. This module decides which of
their facts count for the disruption being investigated.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, UserContext
from supply_risk.access.policy import can_read
from supply_risk.database.session import user_session
from supply_risk.graph.names import normalize_name
from supply_risk.graph.service import GraphService
from supply_risk.investigation.models import Disruption, Kind
from supply_risk.knowledge.search import SearchService
from supply_risk.mcp_servers.client import McpGateway, Server
from supply_risk.mcp_servers.factory import server_factory
from supply_risk.mcp_servers.models import ToolResult
from supply_risk.operations import catalog
from supply_risk.world.feeds import EventFeeds

EVENT_DAYS = timedelta(days=14)
_FREE_TEXT = {
    "trace_impact",
    "read_notices",
    "search_documents",
    "check_events",
    "find_shipments",
}


@dataclass(frozen=True, slots=True)
class Observation:
    """What a tool saw: text for the model and facts for the code."""

    text: str
    facts: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Tool:
    """One named action with a one-line description."""

    name: str
    description: str
    run: Callable[[UserContext, Disruption, str], Observation]


class Toolbox:
    """The tools shared by all agents."""

    def __init__(
        self,
        pool: ConnectionPool,
        graph: GraphService,
        search: SearchService,
        feeds: EventFeeds | None = None,
    ) -> None:
        self._pool = pool
        feeds = feeds or EventFeeds()
        self._mcp = McpGateway(server_factory(pool, graph, search, feeds))
        items = (
            (self.trace_impact, "company name: parts, products and orders affected"),
            (self.stock_cover, "component ID or part code: how long stock lasts"),
            (
                self.orders_at_risk,
                "component ID or part code: orders stock cannot fill",
            ),
            (self.find_substitutes, "part code: approved replacement parts"),
            (self.check_candidate, "part code: qualification and sub-suppliers"),
            (
                self.find_shipments,
                "port or supplier name: shipments not yet arrived",
            ),
            (
                self.shipping_options,
                "shipment ID or part code: ways to ship and how long they take",
            ),
            (self.read_notices, "no argument: what notices say about restarting"),
            (self.search_documents, "question: passages from company documents"),
            (
                self.check_events,
                "supplier, city or country: disasters in the last two weeks",
            ),
        )
        self.tools = {
            run.__name__: Tool(run.__name__, text, run) for run, text in items
        }

    def describe(self, names: tuple[str, ...] = ()) -> str:
        """List tools with their descriptions, all of them by default."""
        return "\n".join(
            f"- {name}: {self.tools[name].description}" for name in names or self.tools
        )

    def trace_impact(
        self, user: UserContext, disruption: Disruption, company: str
    ) -> Observation:
        """Follow the graph from a disrupted company."""
        result = self._knowledge(user, "trace_impact", company=company)
        # Only the disrupted company itself decides what counts as exposed.
        # A port is not in the graph: its shipments decide instead.
        if disruption.kind is Kind.PORT or not _is_disrupted(disruption, company):
            return Observation(result.text)
        return Observation(result.text, {"traced": {company: True}} | result.facts)

    def find_shipments(
        self, user: UserContext, disruption: Disruption, place: str
    ) -> Observation:
        """List open shipments. For a closed port they decide what is exposed."""
        arguments = {"place": place}
        result = self._mcp.call(user, Server.OPERATIONS, "find_shipments", arguments)
        if disruption.kind is not Kind.PORT or not _is_disrupted(disruption, place):
            return _seen(result)
        exposed = {
            item["supplier_part_id"]: item["component_id"]
            for item in result.facts.get("shipments", {}).values()
            if item["status"] == "held"
        }
        facts = {"traced": {place: True}, "exposed": exposed}
        return Observation(result.text, result.facts | facts)

    def shipping_options(
        self, user: UserContext, disruption: Disruption, reference: str
    ) -> Observation:
        """List ways to move a shipment or part."""
        arguments = {"reference": reference}
        tool = "get_freight_options"
        return _seen(self._mcp.call(user, Server.OPERATIONS, tool, arguments))

    def stock_cover(
        self, user: UserContext, disruption: Disruption, item: str
    ) -> Observation:
        """Calculate how long a component lasts."""
        arguments = {"item": item, "as_of": disruption.as_of.isoformat()}
        return _seen(self._mcp.call(user, Server.OPERATIONS, "get_stock", arguments))

    def orders_at_risk(
        self, user: UserContext, disruption: Disruption, item: str
    ) -> Observation:
        """List orders that current stock cannot fill."""
        arguments = {"item": item}
        tool = "get_orders_at_risk"
        return _seen(self._mcp.call(user, Server.OPERATIONS, tool, arguments))

    def find_substitutes(
        self, user: UserContext, disruption: Disruption, part: str
    ) -> Observation:
        """List parts approved to replace a part."""
        return _seen(self._knowledge(user, "find_substitutes", part=part))

    def check_candidate(
        self, user: UserContext, disruption: Disruption, part: str
    ) -> Observation:
        """Gather what decides whether a replacement part is usable."""
        on = disruption.as_of.isoformat()
        return _seen(self._knowledge(user, "check_candidate", part=part, as_of=on))

    def can_answer(self, user: UserContext, name: str, argument: str) -> bool:
        """Return whether a tool could say anything about an argument."""
        if name not in self.tools or not argument:
            return False
        if name in _FREE_TEXT:
            return True
        with user_session(self._pool, user) as conn:
            components = catalog.part_components(conn)
            shipments = {item.id for item in catalog.open_shipments(conn)}
        if name == "shipping_options":
            return argument in shipments or argument in components
        if name in {"find_substitutes", "check_candidate"}:
            return argument in components
        if name == "orders_at_risk" and not can_read(user.role, Label.CUSTOMER):
            return False
        return _component_of(argument, components) is not None

    def read_notices(
        self, user: UserContext, disruption: Disruption, argument: str
    ) -> Observation:
        """Report what notices about the disrupted company state."""
        result = self._knowledge(user, "read_notices", company=disruption.company)
        read = {"notices_read": {disruption.company: True}}
        return Observation(result.text, read | result.facts)

    def search_documents(
        self, user: UserContext, disruption: Disruption, question: str
    ) -> Observation:
        """Search the documents the user may read."""
        return _seen(self._knowledge(user, "search_documents", question=question))

    def check_events(
        self, user: UserContext, disruption: Disruption, place: str
    ) -> Observation:
        """Look for disasters near a supplier or in a named place."""
        window: dict[str, Any] = {
            "start": (disruption.as_of - EVENT_DAYS).isoformat(),
            "end": disruption.as_of.isoformat(),
        }
        with user_session(self._pool, user) as conn:
            sites = catalog.supplier_sites(conn)
        for site in sites:
            if normalize_name(site.name) == normalize_name(place):
                point = {"latitude": site.latitude, "longitude": site.longitude}
                tool, arguments = "events_near", point | window
                break
        else:
            tool, arguments = "events_in", {"place": place} | window
        return _seen(self._mcp.call(user, Server.WORLD_EVENTS, tool, arguments))

    def _knowledge(self, user: UserContext, tool: str, **arguments: str) -> ToolResult:
        """Call the knowledge server."""
        return self._mcp.call(user, Server.KNOWLEDGE, tool, arguments)


def _seen(result: ToolResult) -> Observation:
    """Pass a server's result on unchanged."""
    return Observation(result.text, result.facts)


def _is_disrupted(disruption: Disruption, name: str) -> bool:
    """Return whether a name means the disrupted company or port."""
    return normalize_name(name) == normalize_name(disruption.company)


def _component_of(item: str, components: dict[str, str]) -> str | None:
    """Resolve a part code or component ID to a component ID."""
    if item in components:
        return components[item]
    return item if item in components.values() else None
