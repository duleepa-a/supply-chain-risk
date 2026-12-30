"""Documents and their labelled sections."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from supply_risk.access.models import Label


class DocumentCategory(StrEnum):
    """Kind of business document."""

    CONTRACT = "contract"
    AUDIT = "audit"
    CERTIFICATE = "certificate"
    ENGINEERING_NOTE = "engineering_note"
    NOTICE = "notice"
    POLICY = "policy"


@dataclass(frozen=True, slots=True)
class Section:
    """A headed part of a document with its own label."""

    heading: str
    body: str
    label: Label = Label.GENERAL


@dataclass(frozen=True, slots=True)
class Document:
    """A document before it is rendered to PDF."""

    id: str
    title: str
    category: DocumentCategory
    issued_on: date
    sections: tuple[Section, ...]
    supplier_id: str | None = None
    label: Label = Label.GENERAL

    @property
    def file_name(self) -> str:
        """Return the PDF file name."""
        return f"{self.id}.pdf"

    @property
    def text(self) -> str:
        """Return the text of all sections."""
        return "\n".join(section.body for section in self.sections)
