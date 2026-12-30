"""Structures shared by ingestion and search."""

from dataclasses import dataclass

from supply_risk.access.models import Label


@dataclass(frozen=True, slots=True)
class ParsedSection:
    """A headed block of text read from a PDF."""

    heading: str
    body: str


@dataclass(frozen=True, slots=True)
class Chunk:
    """A piece of a section, ready to be stored."""

    position: int
    section: str
    content: str
    label: Label
    rule_label: Label | None


@dataclass(frozen=True, slots=True)
class Passage:
    """A retrieved chunk that can be cited."""

    document_id: str
    position: int
    title: str
    section: str
    content: str
    label: str

    @property
    def id(self) -> str:
        """Return the citation ID."""
        return f"{self.document_id}#{self.position}"
