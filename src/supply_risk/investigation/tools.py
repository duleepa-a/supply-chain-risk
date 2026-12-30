"""What agents can do. Every tool runs with the user's permissions."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, UserContext
from supply_risk.access.policy import can_read
from supply_risk.analysis.notices import stated_days
from supply_risk.analysis.stock import days_of_cover, orders_at_risk, stock_out_date
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.graph.names import normalize_name
from supply_risk.graph.service import GraphService
from supply_risk.investigation import records
from supply_risk.investigation.models import Disruption
from supply_risk.knowledge.search import SearchService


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
        self, pool: ConnectionPool, graph: GraphService, search: SearchService
    ) -> None:
        self._pool = pool
        self._graph = graph
        self._search = search
        items = (
            (self.trace_impact, "company name: parts, products and orders affected"),
            (self.stock_cover, "component ID or part code: how long stock lasts"),
            (
                self.orders_at_risk,
                "component ID or part code: orders stock cannot fill",
            ),
            (self.find_substitutes, "part code: approved replacement parts"),
            (self.check_candidate, "part code: qualification and sub-suppliers"),
            (self.read_notices, "no argument: what notices say about restarting"),
            (self.search_documents, "question: passages from company documents"),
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
        impact = self._graph.impact(user, company)
        with user_session(self._pool, user) as conn:
            components = records.part_components(conn)
        exposed = {p: components[p] for p in impact.supplier_parts if p in components}
        lines = [f"Supplier parts affected: {exposed or 'none found'}"]
        lines.append(f"Products affected: {impact.products}")
        if can_read(user.role, Label.CUSTOMER):
            lines.append(f"Customer orders affected: {impact.customer_orders}")
        facts: dict[str, Any] = {}
        # Only the disrupted company itself decides what counts as exposed.
        if normalize_name(company) == normalize_name(disruption.company):
            facts = {"traced": {company: True}, "exposed": exposed}
        return Observation("\n".join(lines), facts)

    def stock_cover(
        self, user: UserContext, disruption: Disruption, item: str
    ) -> Observation:
        """Calculate how long a component lasts."""
        with user_session(self._pool, user) as conn:
            component_id = _component_of(item, records.part_components(conn))
            if component_id is None:
                return _unknown(item)
            stock = records.stock_of(conn, component_id)
            incoming = records.incoming_orders(conn, component_id)
        if stock is None:
            return Observation(f"Stock of {component_id} is not recorded")
        usable, daily = stock
        fact = {
            "usable_units": usable,
            "daily_usage": daily,
            "days_cover": days_of_cover(usable, daily),
            "stock_out_date": stock_out_date(
                disruption.as_of, usable, daily
            ).isoformat(),
            "incoming": incoming,
        }
        return Observation(f"{component_id}: {fact}", {"stock": {component_id: fact}})

    def orders_at_risk(
        self, user: UserContext, disruption: Disruption, item: str
    ) -> Observation:
        """List orders that current stock cannot fill."""
        if not can_read(user.role, Label.CUSTOMER):
            return Observation("Customer orders are not available to this role")
        with user_session(self._pool, user) as conn:
            component_id = _component_of(item, records.part_components(conn))
            if component_id is None:
                return _unknown(item)
            stock = records.stock_of(conn, component_id)
            orders, per_product = records.orders_using(conn, component_id)
        if stock is None:
            return Observation(f"Stock of {component_id} is not recorded")
        at_risk = orders_at_risk(orders, stock[0], per_product)
        return Observation(
            f"Orders at risk for {component_id}: {at_risk}",
            {"orders_at_risk": {component_id: at_risk}},
        )

    def find_substitutes(
        self, user: UserContext, disruption: Disruption, part: str
    ) -> Observation:
        """List parts approved to replace a part."""
        with user_session(self._pool, user) as conn:
            components = records.part_components(conn)
        if part not in components:
            parts = sorted(p for p, c in components.items() if c == part)
            if not parts:
                return _unknown(part)
            return Observation(
                f"{part} is a component, not a part code. Ask about its supplier "
                f"parts: {', '.join(parts)}"
            )
        found = self._graph.substitutes(user, part)
        return Observation(
            f"Approved substitutes for {part}: {found or 'none'}",
            {"substitutes": {part: found}},
        )

    def check_candidate(
        self, user: UserContext, disruption: Disruption, part: str
    ) -> Observation:
        """Gather what decides whether a replacement part is usable."""
        with user_session(self._pool, user) as conn:
            supplier = records.supplier_of(conn, part)
        if supplier is None:
            return Observation(f"Unknown part {part}")
        replaces = self._graph.replaces(user, part)
        sources = self._graph.sub_suppliers(user, part)
        shared = sorted(
            {s for old in replaces for s in self._graph.sub_suppliers(user, old)}
            & set(sources)
        )
        fact = {
            "supplier": supplier.name,
            "component": supplier.component_id,
            "qualified": supplier.qualified,
            "replaces": replaces,
            "sub_suppliers": sources,
            "shared_with_replaced": shared,
        }
        return Observation(f"{part}: {fact}", {"candidates": {part: fact}})

    def can_answer(self, user: UserContext, name: str, argument: str) -> bool:
        """Return whether a tool could say anything about an argument."""
        if name not in self.tools or not argument:
            return False
        if name in {"trace_impact", "read_notices", "search_documents"}:
            return True
        with user_session(self._pool, user) as conn:
            components = records.part_components(conn)
        if name in {"find_substitutes", "check_candidate"}:
            return argument in components
        if name == "orders_at_risk" and not can_read(user.role, Label.CUSTOMER):
            return False
        return _component_of(argument, components) is not None

    def read_notices(
        self, user: UserContext, disruption: Disruption, argument: str
    ) -> Observation:
        """Report what notices about the disrupted company state."""
        company = normalize_name(disruption.company)
        with user_session(self._pool, user) as conn:
            found = [
                notice
                for notice in records.notices(conn)
                if company in normalize_name(f"{notice.title} {notice.supplier}")
            ]
            chunks = [chunk for notice in found for chunk in notice.chunks]
            detail = {"subject": disruption.company, "chunks": chunks}
            audit.record(conn, user, "read_notices", detail)
        days = {notice.id: stated_days(notice.content) for notice in found}
        facts = {
            "notices_read": {disruption.company: True},
            "notice_days": {key: value for key, value in days.items() if value},
        }
        text = "\n".join(f"({n.id}) {n.title}: {n.content}" for n in found)
        return Observation(text or "No notices found", facts)

    def search_documents(
        self, user: UserContext, disruption: Disruption, question: str
    ) -> Observation:
        """Search the documents the user may read."""
        passages = self._search.search(user, question, 4)
        text = "\n".join(f"({p.id}) {p.title}: {p.content}" for p in passages)
        return Observation(text or "Nothing found")


def _component_of(item: str, components: dict[str, str]) -> str | None:
    """Resolve a part code or component ID to a component ID."""
    if item in components:
        return components[item]
    return item if item in components.values() else None


def _unknown(item: str) -> Observation:
    """Report a bad ID without implying anything about stock or substitutes."""
    return Observation(f"{item} is not a known ID, so nothing was checked")
