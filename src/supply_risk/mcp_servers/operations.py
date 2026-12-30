"""MCP server for stock, orders and suppliers. Simulated business systems."""

from datetime import date

from mcp.server.mcpserver import MCPServer
from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, UserContext
from supply_risk.access.policy import can_read
from supply_risk.analysis.stock import days_of_cover, orders_at_risk, stock_out_date
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.mcp_servers.models import Identity, ToolResult
from supply_risk.operations import catalog


def build_server(pool: ConnectionPool, identity: Identity) -> MCPServer:
    """Create the operations server for one source of identity."""
    server = MCPServer("operations-mcp", log_level="WARNING")

    @server.tool()
    def get_stock(item: str, as_of: date) -> ToolResult:
        """Return how long a component lasts and what is on order.

        item is a component ID or a supplier part code.
        """
        user = identity()
        with user_session(pool, user) as conn:
            _log(conn, user, "get_stock", item)
            component = _component_of(item, catalog.part_components(conn))
            if component is None:
                return _unknown(item)
            stock = catalog.stock_of(conn, component)
            incoming = catalog.incoming_orders(conn, component)
        if stock is None:
            return ToolResult(text=f"Stock of {component} is not recorded")
        usable, daily = stock
        fact = {
            "usable_units": usable,
            "daily_usage": daily,
            "days_cover": days_of_cover(usable, daily),
            "stock_out_date": stock_out_date(as_of, usable, daily).isoformat(),
            "incoming": incoming,
        }
        return ToolResult(
            text=f"{component}: {fact}", facts={"stock": {component: fact}}
        )

    @server.tool()
    def get_orders_at_risk(item: str) -> ToolResult:
        """Return customer orders that current stock cannot fill.

        item is a component ID or a supplier part code.
        """
        user = identity()
        if not can_read(user.role, Label.CUSTOMER):
            return ToolResult(text="Customer orders are not available to this role")
        with user_session(pool, user) as conn:
            _log(conn, user, "get_orders_at_risk", item)
            component = _component_of(item, catalog.part_components(conn))
            if component is None:
                return _unknown(item)
            stock = catalog.stock_of(conn, component)
            orders, per_product = catalog.orders_using(conn, component)
        if stock is None:
            return ToolResult(text=f"Stock of {component} is not recorded")
        at_risk = orders_at_risk(orders, stock[0], per_product)
        return ToolResult(
            text=f"Orders at risk for {component}: {at_risk}",
            facts={"orders_at_risk": {component: at_risk}},
        )

    @server.tool()
    def list_suppliers() -> ToolResult:
        """Return your company's suppliers and where they are."""
        user = identity()
        with user_session(pool, user) as conn:
            _log(conn, user, "list_suppliers", "")
            sites = catalog.supplier_sites(conn)
        text = "\n".join(
            f"{site.name}: {site.city}, {site.country} "
            f"({site.latitude}, {site.longitude})"
            for site in sites
        )
        return ToolResult(text=text or "No suppliers")

    return server


def _component_of(item: str, components: dict[str, str]) -> str | None:
    """Resolve a part code or component ID to a component ID."""
    if item in components:
        return components[item]
    return item if item in components.values() else None


def _unknown(item: str) -> ToolResult:
    """Report a bad ID without implying anything about stock."""
    return ToolResult(text=f"{item} is not a known ID, so nothing was checked")


def _log(conn: Connection, user: UserContext, action: str, subject: str) -> None:
    """Record what a tool was asked for."""
    audit.record(conn, user, action, {"subject": subject})
