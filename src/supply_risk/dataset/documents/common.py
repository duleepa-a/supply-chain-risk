"""Builds the short documents most suppliers have."""

from datetime import date

from supply_risk.domain.documents import Document, DocumentCategory, Section
from supply_risk.domain.records import Supplier


def build_notice(
    document_id: str,
    title: str,
    issued_on: date,
    text: str,
    supplier: Supplier | None = None,
) -> Document:
    """Build a one-section disruption notice."""
    return Document(
        id=document_id,
        title=title,
        category=DocumentCategory.NOTICE,
        issued_on=issued_on,
        supplier_id=supplier.id if supplier else None,
        sections=(Section("Notice", text),),
    )


def build_audit(
    document_id: str,
    supplier: Supplier,
    issued_on: date,
    *sections: tuple[str, str],
) -> Document:
    """Build a supplier audit from headings and texts."""
    return Document(
        id=document_id,
        title=f"Supplier Audit: {supplier.name}",
        category=DocumentCategory.AUDIT,
        issued_on=issued_on,
        supplier_id=supplier.id,
        sections=tuple(Section(heading, text) for heading, text in sections),
    )
