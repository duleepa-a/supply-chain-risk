"""Saved investigations. The database limits each user to their own."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from psycopg import Connection
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from supply_risk.access.models import UserContext


@dataclass(frozen=True, slots=True)
class Investigation:
    """One investigation and its latest report."""

    id: str
    status: str
    report: dict[str, Any]


def save(conn: Connection, user: UserContext, item: Investigation) -> None:
    """Insert a new investigation."""
    conn.execute(
        "INSERT INTO investigations (id, tenant_id, user_email, role, status, report) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        [
            item.id,
            user.tenant_id,
            user.email,
            user.role.value,
            item.status,
            Jsonb(item.report),
        ],
    )


def find(conn: Connection, investigation_id: str) -> Investigation | None:
    """Return an investigation the user owns."""
    with conn.cursor(row_factory=class_row(Investigation)) as cursor:
        return cursor.execute(
            "SELECT id, status, report FROM investigations WHERE id = %s",
            [investigation_id],
        ).fetchone()


@dataclass(frozen=True, slots=True)
class Summary:
    """One line in the list of investigations."""

    id: str
    status: str
    company: str | None
    outcome: str | None
    created_at: datetime


def list_recent(conn: Connection, limit: int = 50) -> list[Summary]:
    """Return the user's newest investigations."""
    with conn.cursor(row_factory=class_row(Summary)) as cursor:
        return cursor.execute(
            "SELECT id, status, report->'disruption'->>'company' AS company, "
            "report->>'outcome' AS outcome, created_at FROM investigations "
            "ORDER BY created_at DESC LIMIT %s",
            [limit],
        ).fetchall()


def claim(conn: Connection, investigation_id: str) -> bool:
    """Lock a waiting investigation so it is decided only once."""
    row = conn.execute(
        "UPDATE investigations SET status = 'deciding' "
        "WHERE id = %s AND status = 'awaiting_approval' RETURNING id",
        [investigation_id],
    ).fetchone()
    return row is not None


def finish(conn: Connection, item: Investigation) -> None:
    """Store the decided report."""
    conn.execute(
        "UPDATE investigations SET status = %s, report = %s WHERE id = %s",
        [item.status, Jsonb(item.report), item.id],
    )
