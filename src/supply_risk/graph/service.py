"""Graph questions asked on behalf of a user, with audit entries."""

from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.access.policy import allowed_labels
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.graph.models import NodeKind, Path, Relation, node_key
from supply_risk.graph.names import normalize_name
from supply_risk.graph.store import PATH_LIMIT, GraphStore


@dataclass(frozen=True, slots=True)
class Impact:
    """What a company's disruption reaches."""

    company: str
    supplier_parts: list[str]
    products: list[str]
    customer_orders: list[str]
    paths: list[Path]
    truncated: bool


class GraphService:
    """Answers the fixed graph questions. Callers cannot send their own."""

    def __init__(self, pool: ConnectionPool, store: GraphStore) -> None:
        self._pool = pool
        self._store = store

    def impact(self, user: UserContext, company: str) -> Impact:
        """Trace everything that depends on a supplier or sub-supplier."""
        key = node_key(NodeKind.ORGANIZATION, normalize_name(company))
        paths = self._store.paths_from(user.tenant_id, key, allowed_labels(user.role))
        self._audit(user, "trace_impact", company, paths)
        return Impact(
            company=company,
            supplier_parts=_names(paths, NodeKind.SUPPLIER_PART),
            products=_names(paths, NodeKind.PRODUCT),
            customer_orders=_names(paths, NodeKind.CUSTOMER_ORDER),
            paths=paths,
            truncated=len(paths) == PATH_LIMIT,
        )

    def substitutes(self, user: UserContext, part: str) -> list[str]:
        """Return parts approved to replace a supplier part."""
        links = self._store.links(
            user.tenant_id, Relation.CAN_REPLACE, allowed_labels(user.role)
        )
        matches = [link for link in links if link.nodes[1].name == part]
        self._audit(user, "find_substitutes", part, matches)
        return sorted({link.nodes[0].name for link in matches})

    def replaces(self, user: UserContext, part: str) -> list[str]:
        """Return parts that a part is approved to replace."""
        links = self._store.links(
            user.tenant_id, Relation.CAN_REPLACE, allowed_labels(user.role)
        )
        matches = [link for link in links if link.nodes[0].name == part]
        self._audit(user, "find_replaced", part, matches)
        return sorted({link.nodes[1].name for link in matches})

    def sub_suppliers(self, user: UserContext, part: str) -> list[str]:
        """Return the companies a supplier part is known to depend on."""
        allowed = allowed_labels(user.role)
        makes = self._store.links(user.tenant_id, Relation.MAKES, allowed)
        inputs = self._store.links(user.tenant_id, Relation.INPUT_TO, allowed)
        used = [link for link in inputs if link.nodes[1].name == part]
        sub_parts = {link.nodes[0].key for link in used}
        owners = [link for link in makes if link.nodes[1].key in sub_parts]
        self._audit(user, "find_sub_suppliers", part, used + owners)
        return sorted({link.nodes[0].name for link in owners})

    def _audit(
        self, user: UserContext, action: str, subject: str, paths: list[Path]
    ) -> None:
        """Log the question and the evidence returned."""
        chunks = sorted(
            {edge.chunk_id for path in paths for edge in path.edges if edge.chunk_id}
        )
        with user_session(self._pool, user) as conn:
            audit.record(conn, user, action, {"subject": subject, "chunks": chunks})


def _names(paths: list[Path], kind: NodeKind) -> list[str]:
    """Return the distinct names of one kind of node."""
    return sorted(
        {node.name for path in paths for node in path.nodes if node.kind is kind}
    )
