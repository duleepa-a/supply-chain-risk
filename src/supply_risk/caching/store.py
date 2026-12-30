"""Saved answers. The database limits them to one tenant and permission set."""

from typing import Any

from psycopg import Connection
from psycopg.types.json import Jsonb


def fingerprint(conn: Connection) -> str:
    """Return a value that changes when any visible document changes."""
    row = conn.execute(
        "SELECT md5(coalesce(string_agg("
        "document_id || '#' || position || label || md5(content), ',' "
        "ORDER BY document_id, position), '')) FROM chunks"
    ).fetchone()
    return str(row[0]) if row else ""


def find(
    conn: Connection,
    signature: str,
    documents: str,
    vector: list[float],
    threshold: float,
) -> dict[str, Any] | None:
    """Return the closest saved answer that is similar enough."""
    row = conn.execute(
        "SELECT answer, 1 - (embedding <=> %s::vector) FROM answer_cache "
        "WHERE signature = %s AND documents = %s "
        "ORDER BY embedding <=> %s::vector LIMIT 1",
        [str(vector), signature, documents, str(vector)],
    ).fetchone()
    return row[0] if row and row[1] >= threshold else None


def save(
    conn: Connection,
    tenant_id: str,
    signature: str,
    documents: str,
    vector: list[float],
    answer: dict[str, Any],
) -> None:
    """Keep an answer for this tenant and permission set."""
    conn.execute(
        "INSERT INTO answer_cache (tenant_id, signature, documents, embedding, "
        "answer) VALUES (%s, %s, %s, %s::vector, %s)",
        [tenant_id, signature, documents, str(vector), Jsonb(answer)],
    )
