"""SQL for documents and chunks. The database applies the access rules."""

from dataclasses import dataclass
from datetime import date

from psycopg import Connection
from psycopg.rows import class_row

from supply_risk.knowledge.models import Chunk, Passage

_PASSAGE_COLUMNS = "document_id, position, title, section, content, label"


@dataclass(frozen=True, slots=True, kw_only=True)
class DocumentInfo:
    """Details of one document."""

    id: str
    title: str
    category: str
    label: str
    supplier_id: str | None
    issued_on: date
    file_name: str


def add_document(
    conn: Connection,
    tenant_id: str,
    info: DocumentInfo,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> None:
    """Insert a document with its chunks."""
    conn.execute(
        "INSERT INTO documents (tenant_id, id, title, category, label, "
        "supplier_id, issued_on, file_name) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        [
            tenant_id,
            info.id,
            info.title,
            info.category,
            info.label,
            info.supplier_id,
            info.issued_on,
            info.file_name,
        ],
    )
    rows = [
        (
            tenant_id,
            info.id,
            chunk.position,
            info.title,
            chunk.section,
            chunk.content,
            chunk.label,
            chunk.rule_label,
            str(vector),
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO chunks (tenant_id, document_id, position, title, section, "
            "content, label, rule_label, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)",
            rows,
        )


def keyword_search(conn: Connection, question: str, limit: int) -> list[Passage]:
    """Return chunks sharing any word with the question, best first."""
    query = f"""
        WITH terms AS (
            SELECT to_tsquery(
                'simple', string_agg(quote_literal(lexeme), ' | ')
            ) AS query
            FROM unnest(to_tsvector('english', %s))
        )
        SELECT {_PASSAGE_COLUMNS}
        FROM chunks, terms
        WHERE search @@ terms.query
        ORDER BY ts_rank_cd(search, terms.query) DESC, document_id, position
        LIMIT %s
    """
    return _passages(conn, query, [question, limit])


def vector_search(conn: Connection, vector: list[float], limit: int) -> list[Passage]:
    """Return the chunks closest in meaning. The search is exact."""
    query = f"""
        SELECT {_PASSAGE_COLUMNS}
        FROM chunks
        ORDER BY embedding <=> %s::vector, document_id, position
        LIMIT %s
    """
    return _passages(conn, query, [str(vector), limit])


def read_document(conn: Connection, document_id: str) -> list[Passage]:
    """Return the sections of a document that the user may read."""
    query = f"""
        SELECT {_PASSAGE_COLUMNS}
        FROM chunks
        WHERE document_id = %s
        ORDER BY position
    """
    return _passages(conn, query, [document_id])


def release_document(conn: Connection, document_id: str, label: str) -> bool:
    """Give an unreviewed document its label. Return whether it changed."""
    row = conn.execute(
        "SELECT release_document(%s, %s)", [document_id, label]
    ).fetchone()
    return bool(row and row[0])


def _passages(conn: Connection, query: str, params: list[object]) -> list[Passage]:
    """Run a query that returns passages."""
    with conn.cursor(row_factory=class_row(Passage)) as cursor:
        return cursor.execute(query.encode(), params).fetchall()
