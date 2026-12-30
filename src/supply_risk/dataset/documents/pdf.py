"""Renders documents to PDF."""

from datetime import UTC, datetime, time
from pathlib import Path

from fpdf import FPDF

from supply_risk.domain.documents import Document

_FONT = "Helvetica"


def render_pdf(document: Document, folder: Path) -> Path:
    """Write a document as a PDF and return its path."""
    pdf = FPDF()
    pdf.set_creation_date(datetime.combine(document.issued_on, time(), UTC))
    pdf.set_title(document.title)
    pdf.add_page()

    _write(pdf, document.title, size=16, bold=True)
    _write(pdf, f"{document.id} | Issued {document.issued_on.isoformat()}", size=9)
    for section in document.sections:
        pdf.ln(4)
        _write(pdf, section.heading, size=12, bold=True)
        _write(pdf, section.body, size=11)

    folder.mkdir(parents=True, exist_ok=True)
    path = folder / document.file_name
    pdf.output(str(path))
    return path


def _write(pdf: FPDF, text: str, size: int, bold: bool = False) -> None:
    """Write one block of wrapped text."""
    pdf.set_font(_FONT, style="B" if bold else "", size=size)
    pdf.multi_cell(0, size * 0.55, text, new_x="LMARGIN", new_y="NEXT")
