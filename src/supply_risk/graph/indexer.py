"""Adds business records and document facts to the graph."""

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label
from supply_risk.database.session import indexing_session
from supply_risk.graph.business import load_business_graph
from supply_risk.graph.extraction import (
    Dependency,
    Substitute,
    Verified,
    extraction_request,
    verify,
)
from supply_risk.graph.models import Edge, Node, NodeKind, Relation, node_key
from supply_risk.graph.names import normalize_name, similar_pairs
from supply_risk.graph.store import GraphStore
from supply_risk.knowledge import store as documents
from supply_risk.llm.service import LanguageModel


class GraphIndexer:
    """Builds the graph of one tenant at a time."""

    def __init__(
        self, pool: ConnectionPool, store: GraphStore, model: LanguageModel
    ) -> None:
        self._pool = pool
        self._store = store
        self._model = model

    def rebuild(self, tenant_id: str) -> int:
        """Rebuild a tenant's graph and return the document links found."""
        with indexing_session(self._pool, tenant_id) as conn:
            nodes, edges = load_business_graph(conn)
            document_ids = [
                row[0] for row in conn.execute("SELECT id FROM documents ORDER BY id")
            ]
        self._store.clear(tenant_id)
        self._store.add_nodes(tenant_id, nodes)
        self._store.add_edges(tenant_id, edges)
        return sum(self.index_document(tenant_id, item) for item in document_ids)

    def index_document(self, tenant_id: str, document_id: str) -> int:
        """Replace one document's links and return how many it has.

        Links take the label of the passage that proves them, so calling this
        again after a release updates who can see them.
        """
        with indexing_session(self._pool, tenant_id) as conn:
            passages = documents.read_document(conn, document_id)
            parts = {r[0] for r in conn.execute("SELECT id FROM supplier_parts")}

        # Unreviewed text is not sent to the model and adds nothing.
        readable = [p for p in passages if p.label != Label.UNREVIEWED]
        self._store.remove_document(tenant_id, document_id)
        if not readable:
            return 0

        found = self._model.ask(tenant_id, extraction_request(readable))
        nodes, edges = build_links(
            verify(found.dependencies, readable, parts),
            verify(found.substitutes, readable, parts),
        )
        self._store.add_nodes(tenant_id, nodes)
        self._store.add_edges(tenant_id, edges)
        return len(edges)


def build_links(
    dependencies: list[Verified[Dependency]],
    substitutes: list[Verified[Substitute]],
) -> tuple[list[Node], list[Edge]]:
    """Turn verified facts into nodes and links."""
    nodes: list[Node] = []
    edges: list[Edge] = []
    names: list[str] = []

    for item in dependencies:
        fact, label = item.fact, Label(item.passage.label)
        company_name = normalize_name(fact.sub_supplier)
        company = node_key(NodeKind.ORGANIZATION, company_name)
        # Two companies may use the same code, so the maker is in the key.
        sub_part = node_key(NodeKind.SUB_PART, f"{company_name}/{fact.sub_part}")
        part = node_key(NodeKind.SUPPLIER_PART, fact.supplier_part)
        names.append(company_name)
        nodes += [
            Node(company, NodeKind.ORGANIZATION, fact.sub_supplier, label),
            Node(sub_part, NodeKind.SUB_PART, fact.sub_part, label),
        ]
        edges += [
            _edge(company, sub_part, Relation.MAKES, item),
            _edge(sub_part, part, Relation.INPUT_TO, item),
        ]

    for swap in substitutes:
        edges.append(
            _edge(
                node_key(NodeKind.SUPPLIER_PART, swap.fact.part),
                node_key(NodeKind.SUPPLIER_PART, swap.fact.replaces),
                Relation.CAN_REPLACE,
                swap,
            )
        )

    for first, second in similar_pairs(names):
        edges.append(
            Edge(
                node_key(NodeKind.ORGANIZATION, first),
                node_key(NodeKind.ORGANIZATION, second),
                Relation.POSSIBLY_SAME,
            )
        )
    return nodes, edges


def _edge[T: (Dependency, Substitute)](
    source: str, target: str, relation: Relation, item: Verified[T]
) -> Edge:
    """Create a link that remembers its evidence."""
    return Edge(
        source,
        target,
        relation,
        Label(item.passage.label),
        item.passage.document_id,
        item.passage.id,
        item.fact.quote,
    )
