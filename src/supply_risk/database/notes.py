"""Notes on investigations. The database limits each user to their own."""

from dataclasses import dataclass
from datetime import datetime

from psycopg import Connection
from psycopg.rows import class_row

from supply_risk.access.models import UserContext


@dataclass(frozen=True, slots=True)
class Note:
    """One note and whether a person has accepted it."""

    id: int
    investigation_id: str
    note: str
    status: str
    created_at: datetime


def add(
    conn: Connection, user: UserContext, investigation_id: str, text: str
) -> int | None:
    """Save a pending note. Return None if the investigation is not visible."""
    row = conn.execute(
        "INSERT INTO investigation_notes "
        "(investigation_id, tenant_id, user_email, role, note) "
        "SELECT id, %s, %s, %s, %s FROM investigations WHERE id = %s "
        "RETURNING id",
        [user.tenant_id, user.email, user.role.value, text, investigation_id],
    ).fetchone()
    return row[0] if row else None


def list_for(conn: Connection, investigation_id: str) -> list[Note]:
    """Return the notes on one investigation, oldest first."""
    with conn.cursor(row_factory=class_row(Note)) as cursor:
        return cursor.execute(
            "SELECT id, investigation_id, note, status, created_at "
            "FROM investigation_notes WHERE investigation_id = %s ORDER BY id",
            [investigation_id],
        ).fetchall()


def decide(
    conn: Connection, investigation_id: str, note_id: int, approved: bool
) -> bool:
    """Approve or reject a pending note. Return False if there is none."""
    row = conn.execute(
        "UPDATE investigation_notes SET status = %s "
        "WHERE id = %s AND investigation_id = %s AND status = 'pending' "
        "RETURNING id",
        ["approved" if approved else "rejected", note_id, investigation_id],
    ).fetchone()
    return row is not None
