"""Reads a PDF into headed sections, using bold text to find headings."""

from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from supply_risk.knowledge.models import ParsedSection

MAX_PAGES = 50
UNTITLED = "Document"
_TITLE_SIZE = 14.0


class UnreadableDocumentError(Exception):
    """Raised when a file is not a usable text PDF."""


def parse_pdf(data: bytes) -> list[ParsedSection]:
    """Split a PDF into sections."""
    try:
        sections = _group(_read_lines(data))
    except (PyPdfError, ValueError, KeyError) as error:
        raise UnreadableDocumentError("The file is not a readable PDF") from error
    if not sections:
        raise UnreadableDocumentError("The PDF has no text to index")
    return sections


def _read_lines(data: bytes) -> list[tuple[str, bool, float]]:
    """Return each line with whether it is bold and its font size."""
    reader = PdfReader(BytesIO(data))
    if len(reader.pages) > MAX_PAGES:
        raise UnreadableDocumentError(f"PDFs are limited to {MAX_PAGES} pages")

    lines: list[tuple[str, bool, float]] = []

    def visit(
        text: str,
        _cm: list[float],
        _tm: list[float],
        font: dict[str, object] | None,
        size: float,
    ) -> None:
        """Collect one text fragment."""
        bold = font is not None and "Bold" in str(font.get("/BaseFont", ""))
        for line in text.splitlines():
            if line.strip():
                lines.append((line.strip(), bold, size))

    for page in reader.pages:
        page.extract_text(visitor_text=visit)
    return lines


def _group(lines: list[tuple[str, bool, float]]) -> list[ParsedSection]:
    """Join lines under the heading above them, skipping the title block."""
    sections: list[tuple[str, list[str]]] = []
    in_title_block = False
    for text, bold, size in lines:
        if bold and size >= _TITLE_SIZE:
            in_title_block = True
        elif bold:
            sections.append((text, []))
            in_title_block = False
        elif not in_title_block:
            if not sections:
                sections.append((UNTITLED, []))
            sections[-1][1].append(text)
    return [ParsedSection(head, " ".join(body)) for head, body in sections if body]
