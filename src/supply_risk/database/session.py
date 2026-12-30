"""Database sessions that always apply the user's access rules."""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.access.policy import allowed_labels


@contextmanager
def user_session(pool: ConnectionPool, user: UserContext) -> Iterator[Connection]:
    """Open a transaction limited to what the user may read."""
    labels = ",".join(sorted(allowed_labels(user.role)))
    with pool.connection() as conn, conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true), "
            "set_config('app.allowed_labels', %s, true), "
            "set_config('app.user_email', %s, true), "
            "set_config('app.role', %s, true)",
            [user.tenant_id, labels, user.email, user.role.value],
        )
        yield conn
