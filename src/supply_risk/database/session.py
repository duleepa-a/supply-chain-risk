"""Database sessions that always apply the user's access rules."""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg import Connection
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, UserContext
from supply_risk.access.policy import allowed_labels


@contextmanager
def user_session(pool: ConnectionPool, user: UserContext) -> Iterator[Connection]:
    """Open a transaction limited to what the user may read."""
    with _session(pool, user.tenant_id, allowed_labels(user.role)) as conn:
        conn.execute(
            "SELECT set_config('app.user_email', %s, true), "
            "set_config('app.role', %s, true)",
            [user.email, user.role.value],
        )
        yield conn


@contextmanager
def indexing_session(pool: ConnectionPool, tenant_id: str) -> Iterator[Connection]:
    """Open a session that reads every label of one tenant.

    Only for background indexing. Never use it to answer a user.
    """
    with _session(pool, tenant_id, frozenset(Label)) as conn:
        yield conn


@contextmanager
def _session(
    pool: ConnectionPool, tenant_id: str, allowed: frozenset[Label]
) -> Iterator[Connection]:
    """Open a transaction with the access settings the database checks."""
    labels = ",".join(sorted(allowed))
    with pool.connection() as conn, conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true), "
            "set_config('app.allowed_labels', %s, true)",
            [tenant_id, labels],
        )
        yield conn
