"""Leak tests that run directly against the database rules."""

import psycopg
import pytest
from psycopg import sql
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Label, Role, UserContext
from supply_risk.access.policy import can_read
from supply_risk.config import DB_SCHEMA
from supply_risk.database.session import user_session

TABLE_LABELS = {
    "suppliers": Label.GENERAL,
    "components": Label.GENERAL,
    "supplier_parts": Label.GENERAL,
    "products": Label.GENERAL,
    "bom_lines": Label.GENERAL,
    "stock_levels": Label.GENERAL,
    "purchase_orders": Label.GENERAL,
    "documents": Label.GENERAL,
    "supplier_prices": Label.PRICING,
    "customer_orders": Label.CUSTOMER,
}


def make_user(tenant_id: str, role: Role) -> UserContext:
    """Create a user for one tenant and role."""
    return UserContext("test@example.com", tenant_id, role)


@pytest.mark.parametrize("tenant_id", ["orvane", "tessmark"])
@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("table", list(TABLE_LABELS))
def test_rows_are_limited_to_tenant_and_label(
    pool: ConnectionPool, tenant_id: str, role: Role, table: str
) -> None:
    """Each role sees only its own tenant, and only permitted labels."""
    query = sql.SQL("SELECT DISTINCT tenant_id FROM {}").format(sql.Identifier(table))
    with user_session(pool, make_user(tenant_id, role)) as conn:
        tenants = [row[0] for row in conn.execute(query)]

    expected = [tenant_id] if can_read(role, TABLE_LABELS[table]) else []
    assert tenants == expected


@pytest.mark.parametrize("table", list(TABLE_LABELS))
def test_missing_identity_returns_nothing(pool: ConnectionPool, table: str) -> None:
    """Forgetting to set the user hides everything instead of leaking."""
    with user_session(pool, make_user("orvane", Role.OPERATIONS_MANAGER)):
        pass
    query = sql.SQL("SELECT * FROM {}").format(sql.Identifier(table))
    with pool.connection() as conn:
        assert conn.execute(query).fetchall() == []


def test_every_table_is_covered(pool: ConnectionPool) -> None:
    """A new readable table must have rules and be added to these tests."""
    query = """
        SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity
        FROM pg_class AS c
        WHERE c.relnamespace = %s::regnamespace
          AND c.relkind IN ('r', 'v', 'm', 'p')
          AND has_table_privilege(c.oid, 'SELECT')
    """
    with pool.connection() as conn:
        tables = dict(conn.execute(query, [DB_SCHEMA]).fetchall())
    assert set(tables) == set(TABLE_LABELS)
    assert all(tables.values())


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM users",
        "SELECT * FROM tenants",
        "DELETE FROM stock_levels",
        "UPDATE documents SET label = 'general'",
        "ALTER TABLE customer_orders DISABLE ROW LEVEL SECURITY",
    ],
)
def test_forbidden_statements_fail(pool: ConnectionPool, statement: str) -> None:
    """The application user cannot read users, write data or drop rules."""
    user = make_user("orvane", Role.OPERATIONS_MANAGER)
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        user_session(pool, user) as conn,
    ):
        conn.execute(statement)
