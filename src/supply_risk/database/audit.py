"""The audit log of who retrieved or changed what."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from psycopg import Connection
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from supply_risk.access.models import UserContext


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """One logged action."""

    created_at: datetime
    user_email: str
    role: str
    action: str
    detail: dict[str, Any]


def record(
    conn: Connection, user: UserContext, action: str, detail: dict[str, Any]
) -> None:
    """Add one entry in the same transaction as the action."""
    conn.execute(
        "INSERT INTO audit_log (tenant_id, user_email, role, action, detail) "
        "VALUES (%s, %s, %s, %s, %s)",
        [user.tenant_id, user.email, user.role.value, action, Jsonb(detail)],
    )


def list_entries(conn: Connection, limit: int = 100) -> list[AuditEntry]:
    """Return the newest entries. Only administrators see any."""
    with conn.cursor(row_factory=class_row(AuditEntry)) as cursor:
        return cursor.execute(
            "SELECT created_at, user_email, role, action, detail "
            "FROM audit_log ORDER BY id DESC LIMIT %s",
            [limit],
        ).fetchall()
