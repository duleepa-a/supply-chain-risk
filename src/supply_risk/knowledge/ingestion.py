"""Turns a PDF into labelled, searchable chunks."""

from dataclasses import replace

from psycopg import Connection

from supply_risk.access.models import Label
from supply_risk.knowledge import store
from supply_risk.knowledge.chunking import build_chunks
from supply_risk.knowledge.embeddings import Embedder
from supply_risk.knowledge.parsing import UNTITLED, parse_pdf
from supply_risk.knowledge.store import DocumentInfo

_CONTRACT = "contract"


def index_pdf(
    conn: Connection,
    embedder: Embedder,
    tenant_id: str,
    info: DocumentInfo,
    data: bytes,
) -> DocumentInfo:
    """Parse, label, embed and store one document. Return what was stored."""
    sections = parse_pdf(data)

    # A contract without headings cannot be labelled by section, so hide it.
    if info.category == _CONTRACT and any(s.heading == UNTITLED for s in sections):
        info = replace(info, label=Label.UNREVIEWED.value)

    chunks = build_chunks(sections, Label(info.label))
    vectors = embedder.embed_passages(
        [f"{info.title}. {item.section}. {item.content}" for item in chunks]
    )
    store.add_document(conn, tenant_id, info, chunks, vectors)
    return info
