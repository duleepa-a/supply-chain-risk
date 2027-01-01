"""Business record queries used by the MCP tools."""

from dataclasses import dataclass
from datetime import date

from psycopg import Connection
from psycopg.rows import class_row

from supply_risk.analysis.certificates import is_valid_on
from supply_risk.domain.records import CustomerOrder, FreightOption


@dataclass(frozen=True, slots=True)
class PartSupplier:
    """Who sells a part and whether they are qualified."""

    name: str
    component_id: str
    qualified: bool


@dataclass(frozen=True, slots=True)
class Notice:
    """A disruption notice the user may read."""

    id: str
    title: str
    supplier: str
    content: str
    chunks: list[str]


def notices(conn: Connection) -> list[Notice]:
    """Return every visible notice with its text."""
    with conn.cursor(row_factory=class_row(Notice)) as cursor:
        return cursor.execute(
            "SELECT d.id, d.title, coalesce(s.name, '') AS supplier, "
            "string_agg(c.content, ' ' ORDER BY c.position) AS content, "
            "array_agg(c.document_id || '#' || c.position) AS chunks "
            "FROM documents AS d "
            "JOIN chunks AS c ON c.document_id = d.id "
            "LEFT JOIN suppliers AS s ON s.id = d.supplier_id "
            "WHERE d.category = 'notice' "
            "GROUP BY d.id, d.title, s.name ORDER BY d.id"
        ).fetchall()


def part_components(conn: Connection) -> dict[str, str]:
    """Map every supplier part to its component."""
    rows = conn.execute("SELECT id, component_id FROM supplier_parts")
    return {part: component for part, component in rows}


def stock_of(conn: Connection, component_id: str) -> tuple[int, int] | None:
    """Return total usable stock and daily usage of a component."""
    row = conn.execute(
        "SELECT sum(usable_units)::int, sum(daily_usage)::int "
        "FROM stock_levels WHERE component_id = %s",
        [component_id],
    ).fetchone()
    return (row[0], row[1]) if row and row[0] is not None else None


def incoming_orders(conn: Connection, component_id: str) -> list[str]:
    """Describe purchase orders not yet received."""
    rows = conn.execute(
        "SELECT o.id, o.supplier_part_id, o.units, o.due_date "
        "FROM purchase_orders AS o "
        "JOIN supplier_parts AS p ON p.id = o.supplier_part_id "
        "WHERE p.component_id = %s ORDER BY o.due_date",
        [component_id],
    )
    return [f"{i}: {units} of {part} due {due}" for i, part, units, due in rows]


def orders_using(
    conn: Connection, component_id: str
) -> tuple[list[CustomerOrder], int]:
    """Return customer orders needing a component and units per product."""
    with conn.cursor(row_factory=class_row(CustomerOrder)) as cursor:
        orders = cursor.execute(
            "SELECT o.id, o.customer_name, o.product_id, o.units, o.due_date "
            "FROM customer_orders AS o "
            "JOIN bom_lines AS b ON b.product_id = o.product_id "
            "WHERE b.component_id = %s",
            [component_id],
        ).fetchall()
    row = conn.execute(
        "SELECT max(quantity) FROM bom_lines WHERE component_id = %s",
        [component_id],
    ).fetchone()
    return orders, (row[0] if row and row[0] else 1)


def supplier_of(conn: Connection, part: str, on: date) -> PartSupplier | None:
    """Return a part's supplier.

    A contract, or a certificate still valid on the date, qualifies them.
    """
    row = conn.execute(
        "SELECT s.id, s.name, p.component_id FROM supplier_parts AS p "
        "JOIN suppliers AS s ON s.id = p.supplier_id WHERE p.id = %s",
        [part],
    ).fetchone()
    if row is None:
        return None
    supplier_id, name, component = row
    documents = conn.execute(
        "SELECT d.category, string_agg(c.content, ' ') FROM documents AS d "
        "JOIN chunks AS c ON c.document_id = d.id "
        "WHERE d.supplier_id = %s AND d.category IN ('contract', 'certificate') "
        "GROUP BY d.id, d.category",
        [supplier_id],
    ).fetchall()
    qualified = any(
        category == "contract" or is_valid_on(text, on) for category, text in documents
    )
    return PartSupplier(name, component, qualified)


@dataclass(frozen=True, slots=True)
class OpenShipment:
    """A shipment with the component and supplier it belongs to."""

    id: str
    supplier_part_id: str
    component_id: str
    supplier: str
    units: int
    origin_port: str
    status: str
    transit_days: int


def open_shipments(conn: Connection) -> list[OpenShipment]:
    """Return every shipment that has not arrived."""
    with conn.cursor(row_factory=class_row(OpenShipment)) as cursor:
        return cursor.execute(
            "SELECT h.id, h.supplier_part_id, p.component_id, s.name AS supplier, "
            "h.units, h.origin_port, h.status, h.transit_days "
            "FROM shipments AS h "
            "JOIN supplier_parts AS p ON p.id = h.supplier_part_id "
            "JOIN suppliers AS s ON s.id = p.supplier_id ORDER BY h.id"
        ).fetchall()


def freight_options(conn: Connection, reference: str) -> list[FreightOption]:
    """Return ways to move a shipment or part, fastest first."""
    with conn.cursor(row_factory=class_row(FreightOption)) as cursor:
        return cursor.execute(
            "SELECT id, reference, method, via, transit_days, cost_usd "
            "FROM freight_options WHERE reference = %s "
            "ORDER BY transit_days, cost_usd",
            [reference],
        ).fetchall()


@dataclass(frozen=True, slots=True)
class SupplierSite:
    """Where a supplier is."""

    name: str
    city: str
    country: str
    latitude: float
    longitude: float


def supplier_sites(conn: Connection) -> list[SupplierSite]:
    """Return every supplier's location."""
    with conn.cursor(row_factory=class_row(SupplierSite)) as cursor:
        return cursor.execute(
            "SELECT name, city, country, latitude, longitude "
            "FROM suppliers ORDER BY name"
        ).fetchall()
