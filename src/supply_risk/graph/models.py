"""Nodes, links and paths of the knowledge graph."""

from dataclasses import dataclass
from enum import StrEnum

from supply_risk.access.models import Label


class NodeKind(StrEnum):
    """What a node represents."""

    ORGANIZATION = "organization"
    SUB_PART = "sub_part"
    SUPPLIER_PART = "supplier_part"
    COMPONENT = "component"
    PRODUCT = "product"
    CUSTOMER_ORDER = "customer_order"


class Relation(StrEnum):
    """How two nodes are connected, in the direction a disruption spreads."""

    MAKES = "MAKES"
    INPUT_TO = "INPUT_TO"
    FULFILS = "FULFILS"
    USED_IN = "USED_IN"
    ORDERED_IN = "ORDERED_IN"
    CAN_REPLACE = "CAN_REPLACE"
    POSSIBLY_SAME = "POSSIBLY_SAME"


@dataclass(frozen=True, slots=True)
class Node:
    """One entity."""

    key: str
    kind: NodeKind
    name: str
    label: Label = Label.GENERAL


@dataclass(frozen=True, slots=True)
class Edge:
    """One link and where it came from."""

    source: str
    target: str
    relation: Relation
    label: Label = Label.GENERAL
    document_id: str | None = None
    chunk_id: str | None = None
    quote: str | None = None


@dataclass(frozen=True, slots=True)
class Path:
    """A chain of nodes, with the links that prove each step."""

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]


def node_key(kind: NodeKind, identifier: str) -> str:
    """Return the unique key of a node inside one tenant."""
    return f"{kind}:{identifier}"
