"""Response shapes shared by several routes."""

from pydantic import BaseModel

from supply_risk.knowledge.models import Passage


class PassageResponse(BaseModel):
    """A citable piece of a document."""

    citation_id: str
    document_id: str
    title: str
    section: str
    content: str
    label: str

    @classmethod
    def from_passage(cls, passage: Passage) -> "PassageResponse":
        """Build a response from a passage."""
        return cls(
            citation_id=passage.id,
            document_id=passage.document_id,
            title=passage.title,
            section=passage.section,
            content=passage.content,
            label=passage.label,
        )
