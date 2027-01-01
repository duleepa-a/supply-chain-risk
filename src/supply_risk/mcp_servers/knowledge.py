"""MCP server for documents, the knowledge graph and investigation notes."""

from datetime import date

from mcp.server.mcpserver import MCPServer
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label
from supply_risk.access.policy import can_read
from supply_risk.analysis.notices import says_operating, stated_days
from supply_risk.database import audit, notes
from supply_risk.database.session import user_session
from supply_risk.graph.names import normalize_name
from supply_risk.graph.service import GraphService
from supply_risk.knowledge.search import SearchService
from supply_risk.mcp_servers.models import Identity, ToolResult
from supply_risk.operations import catalog


def build_server(
    pool: ConnectionPool,
    graph: GraphService,
    search: SearchService,
    identity: Identity,
) -> MCPServer:
    """Create the knowledge server for one source of identity."""
    server = MCPServer("knowledge-mcp", log_level="WARNING")

    @server.tool()
    def search_documents(question: str) -> ToolResult:
        """Return the most relevant passages from company documents."""
        passages = search.search(identity(), question, 4)
        text = "\n".join(f"({p.id}) {p.title}: {p.content}" for p in passages)
        return ToolResult(text=text or "Nothing found")

    @server.tool()
    def trace_impact(company: str) -> ToolResult:
        """Return the parts, products and orders that depend on a company."""
        user = identity()
        impact = graph.impact(user, company)
        with user_session(pool, user) as conn:
            components = catalog.part_components(conn)
        exposed = {p: components[p] for p in impact.supplier_parts if p in components}
        lines = [f"Supplier parts affected: {exposed or 'none found'}"]
        lines.append(f"Products affected: {impact.products}")
        if can_read(user.role, Label.CUSTOMER):
            lines.append(f"Customer orders affected: {impact.customer_orders}")
        return ToolResult(text="\n".join(lines), facts={"exposed": exposed})

    @server.tool()
    def find_substitutes(part: str) -> ToolResult:
        """Return supplier parts approved to replace a supplier part."""
        user = identity()
        with user_session(pool, user) as conn:
            components = catalog.part_components(conn)
        if part not in components:
            parts = sorted(p for p, c in components.items() if c == part)
            if not parts:
                return _unknown(part)
            return ToolResult(
                text=f"{part} is a component, not a part code. Ask about its "
                f"supplier parts: {', '.join(parts)}"
            )
        found = graph.substitutes(user, part)
        return ToolResult(
            text=f"Approved substitutes for {part}: {found or 'none'}",
            facts={"substitutes": {part: found}},
        )

    @server.tool()
    def check_candidate(part: str, as_of: date | None = None) -> ToolResult:
        """Return a part's qualification and any shared sub-suppliers."""
        user = identity()
        with user_session(pool, user) as conn:
            supplier = catalog.supplier_of(conn, part, as_of or date.today())
            audit.record(conn, user, "check_candidate", {"subject": part})
        if supplier is None:
            return _unknown(part)
        replaces = graph.replaces(user, part)
        sources = graph.sub_suppliers(user, part)
        shared = sorted(
            {s for old in replaces for s in graph.sub_suppliers(user, old)}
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
        return ToolResult(text=f"{part}: {fact}", facts={"candidates": {part: fact}})

    @server.tool()
    def read_notices(company: str) -> ToolResult:
        """Return a company's notices and how long each says it will be down."""
        user = identity()
        wanted = normalize_name(company)
        with user_session(pool, user) as conn:
            found = [
                notice
                for notice in catalog.notices(conn)
                if wanted
                and wanted in normalize_name(f"{notice.title} {notice.supplier}")
            ]
            chunks = [chunk for notice in found for chunk in notice.chunks]
            detail = {"subject": company, "chunks": chunks}
            audit.record(conn, user, "read_notices", detail)
        days = {notice.id: stated_days(notice.content) for notice in found}
        text = "\n".join(f"({n.id}) {n.title}: {n.content}" for n in found)
        operating = {n.id: True for n in found if says_operating(n.content)}
        return ToolResult(
            text=text or "No notices found",
            facts={
                "notice_days": {key: value for key, value in days.items() if value},
                "operating": operating,
            },
        )

    @server.tool()
    def add_investigation_note(investigation_id: str, note: str) -> ToolResult:
        """Propose a note on your investigation. A person must approve it."""
        user = identity()
        if not 0 < len(note) <= 1000:
            return ToolResult(text="A note needs 1 to 1000 characters")
        with user_session(pool, user) as conn:
            note_id = notes.add(conn, user, investigation_id, note)
            if note_id is None:
                return ToolResult(text="Investigation not found")
            detail = {"investigation": investigation_id, "note": note_id}
            audit.record(conn, user, "propose_note", detail)
        return ToolResult(text=f"Note {note_id} saved. It is waiting for approval")

    return server


def _unknown(part: str) -> ToolResult:
    """Report a bad part code without implying anything about it."""
    return ToolResult(text=f"{part} is not a known ID, so nothing was checked")
