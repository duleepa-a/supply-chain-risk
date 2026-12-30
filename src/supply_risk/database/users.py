"""User lookup for login."""

from dataclasses import dataclass

from psycopg import Connection
from psycopg.rows import class_row

from supply_risk.access.models import Role, UserContext


@dataclass(frozen=True, slots=True)
class StoredUser:
    """A user as saved in the database."""

    email: str
    tenant_id: str
    role: str
    password_hash: str

    def to_context(self) -> UserContext:
        """Return the identity used after login."""
        return UserContext(self.email, self.tenant_id, Role(self.role))


def find_user(conn: Connection, email: str) -> StoredUser | None:
    """Return the user with this email, if there is one."""
    with conn.cursor(row_factory=class_row(StoredUser)) as cursor:
        return cursor.execute("SELECT * FROM find_user(%s)", [email]).fetchone()
