"""Nodes and links that come straight from business records."""

from psycopg import Connection

from supply_risk.access.models import Label
from supply_risk.graph.models import Edge, Node, NodeKind, Relation, node_key
from supply_risk.graph.names import normalize_name


def load_business_graph(conn: Connection) -> tuple[list[Node], list[Edge]]:
    """Build the part of the graph that a database join could also find."""
    nodes: list[Node] = []
    edges: list[Edge] = []

    for name, part_id, component_id in conn.execute(
        "SELECT s.name, p.id, p.component_id FROM supplier_parts AS p "
        "JOIN suppliers AS s ON s.id = p.supplier_id"
    ):
        company = node_key(NodeKind.ORGANIZATION, normalize_name(name))
        part = node_key(NodeKind.SUPPLIER_PART, part_id)
        component = node_key(NodeKind.COMPONENT, component_id)
        nodes += [
            Node(company, NodeKind.ORGANIZATION, name),
            Node(part, NodeKind.SUPPLIER_PART, part_id),
        ]
        edges += [
            Edge(company, part, Relation.MAKES),
            Edge(part, component, Relation.FULFILS),
        ]

    for kind, table in (
        (NodeKind.COMPONENT, "components"),
        (NodeKind.PRODUCT, "products"),
    ):
        for item_id, name in conn.execute(f"SELECT id, name FROM {table}".encode()):
            nodes.append(Node(node_key(kind, item_id), kind, name))

    for product_id, component_id in conn.execute(
        "SELECT product_id, component_id FROM bom_lines"
    ):
        edges.append(
            Edge(
                node_key(NodeKind.COMPONENT, component_id),
                node_key(NodeKind.PRODUCT, product_id),
                Relation.USED_IN,
            )
        )

    for order_id, product_id in conn.execute(
        "SELECT id, product_id FROM customer_orders"
    ):
        order = node_key(NodeKind.CUSTOMER_ORDER, order_id)
        nodes.append(Node(order, NodeKind.CUSTOMER_ORDER, order_id, Label.CUSTOMER))
        edges.append(
            Edge(
                node_key(NodeKind.PRODUCT, product_id),
                order,
                Relation.ORDERED_IN,
                Label.CUSTOMER,
            )
        )
    return nodes, edges
