"""All Cypher lives here. Every query is limited to one tenant and its labels."""

from collections.abc import Iterable
from dataclasses import asdict
from typing import Any

from neo4j import Driver

from supply_risk.access.models import Label
from supply_risk.graph.models import Edge, Node, NodeKind, Path, Relation

PATH_LIMIT = 200
_SPREADS = "MAKES|INPUT_TO|FULFILS|USED_IN|ORDERED_IN"


class GraphStore:
    """Reads and writes one namespace of the graph."""

    def __init__(self, driver: Driver, namespace: str = "") -> None:
        self._driver = driver
        self._namespace = namespace

    def create_constraints(self) -> None:
        """Make node keys unique inside a tenant."""
        self._driver.execute_query(
            "CREATE CONSTRAINT entity_key IF NOT EXISTS "
            "FOR (n:Entity) REQUIRE (n.tenant, n.key) IS UNIQUE"
        )

    def clear(self, tenant_id: str) -> None:
        """Delete everything belonging to one tenant."""
        self._driver.execute_query(
            "MATCH (n:Entity {tenant: $tenant}) DETACH DELETE n",
            tenant=self._tenant(tenant_id),
        )

    def add_nodes(self, tenant_id: str, nodes: Iterable[Node]) -> None:
        """Create nodes that do not exist yet."""
        self._driver.execute_query(
            "UNWIND $rows AS row "
            "MERGE (n:Entity {tenant: $tenant, key: row.key}) "
            "ON CREATE SET n.kind = row.kind, n.name = row.name, "
            "n.label = row.label "
            # Also named in a general passage, so the name is not sensitive.
            "ON MATCH SET n.label = CASE row.label "
            "WHEN 'general' THEN 'general' ELSE n.label END",
            rows=[asdict(node) for node in nodes],
            tenant=self._tenant(tenant_id),
        )

    def add_edges(self, tenant_id: str, edges: Iterable[Edge]) -> None:
        """Create links between existing nodes."""
        grouped: dict[Relation, list[dict[str, Any]]] = {}
        for edge in edges:
            grouped.setdefault(edge.relation, []).append(asdict(edge))

        for relation, rows in grouped.items():
            # The relation name comes from our own enum, never from text.
            self._driver.execute_query(
                "UNWIND $rows AS row "
                "MATCH (a:Entity {tenant: $tenant, key: row.source}) "
                "MATCH (b:Entity {tenant: $tenant, key: row.target}) "
                f"MERGE (a)-[r:{relation.value} "
                "{chunk_id: coalesce(row.chunk_id, '')}]->(b) "
                "SET r.tenant = $tenant, r.label = row.label, "
                "r.document_id = row.document_id, r.quote = row.quote",
                rows=rows,
                tenant=self._tenant(tenant_id),
            )

    def remove_document(self, tenant_id: str, document_id: str) -> None:
        """Delete the links that came from one document."""
        self._driver.execute_query(
            "MATCH (:Entity {tenant: $tenant})-[r {document_id: $document}]->() "
            "DELETE r",
            tenant=self._tenant(tenant_id),
            document=document_id,
        )

    def paths_from(
        self, tenant_id: str, key: str, allowed: frozenset[Label]
    ) -> list[Path]:
        """Return permitted paths from a node to products and orders."""
        return self._paths(
            f"MATCH p = (start:Entity {{tenant: $tenant, key: $key}})"
            f"-[:{_SPREADS}*1..6]->(target:Entity) "
            "WHERE target.kind IN $targets",
            tenant_id,
            allowed,
            key=key,
            targets=[NodeKind.PRODUCT.value, NodeKind.CUSTOMER_ORDER.value],
        )

    def links(
        self, tenant_id: str, relation: Relation, allowed: frozenset[Label]
    ) -> list[Path]:
        """Return every permitted single link of one kind."""
        return self._paths(
            f"MATCH p = (:Entity {{tenant: $tenant}})-[:{relation.value}]->(:Entity) "
            "WHERE true",
            tenant_id,
            allowed,
        )

    def _paths(
        self,
        match: str,
        tenant_id: str,
        allowed: frozenset[Label],
        **params: object,
    ) -> list[Path]:
        """Run a path query with the permission check added to it."""
        records, _, _ = self._driver.execute_query(
            f"{match} "
            "AND all(r IN relationships(p) "
            "        WHERE r.tenant = $tenant AND r.label IN $allowed) "
            "AND all(n IN nodes(p) "
            "        WHERE n.tenant = $tenant AND n.label IN $allowed) "
            "RETURN [n IN nodes(p) | properties(n)] AS nodes, "
            "[r IN relationships(p) | {source: startNode(r).key, "
            " target: endNode(r).key, relation: type(r), label: r.label, "
            " document_id: r.document_id, chunk_id: r.chunk_id, "
            " quote: r.quote}] AS edges "
            "ORDER BY length(p) LIMIT $limit",
            {
                "tenant": self._tenant(tenant_id),
                "allowed": sorted(allowed),
                "limit": PATH_LIMIT,
                **params,
            },
        )
        return [_to_path(record["nodes"], record["edges"]) for record in records]

    def _tenant(self, tenant_id: str) -> str:
        """Return the tenant value stored in this namespace."""
        return f"{self._namespace}{tenant_id}"


def _to_path(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> Path:
    """Convert query rows into model objects."""
    return Path(
        nodes=tuple(
            Node(n["key"], NodeKind(n["kind"]), n["name"], Label(n["label"]))
            for n in nodes
        ),
        edges=tuple(
            Edge(
                e["source"],
                e["target"],
                Relation(e["relation"]),
                Label(e["label"]),
                e["document_id"],
                e["chunk_id"] or None,
                e["quote"],
            )
            for e in edges
        ),
    )
