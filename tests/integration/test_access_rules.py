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
    "shipments": Label.GENERAL,
    "freight_options": Label.GENERAL,
    "documents": Label.GENERAL,
    "chunks": Label.GENERAL,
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
    # Logs and investigations have their own rules, tested elsewhere.
    own_rules = {
        "audit_log",
        "llm_calls",
        "investigations",
        "investigation_notes",
        "answer_cache",
        "answer_requests",
    }
    assert set(tables) == {*TABLE_LABELS, *own_rules}
    assert all(tables.values())


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM users",
        "SELECT * FROM tenants",
        "DELETE FROM stock_levels",
        "DELETE FROM chunks",
        "UPDATE chunks SET label = 'general'",
        "DELETE FROM audit_log",
        "UPDATE audit_log SET user_email = 'x'",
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


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO documents (tenant_id, id, title, category, label, issued_on, "
        "file_name) VALUES ('tessmark', 'X', 'X', 'notice', 'general', now(), 'x')",
        "INSERT INTO audit_log (tenant_id, user_email, role, action, detail) "
        "VALUES ('orvane', 'someone@else', 'operations_manager', 'search', '{}')",
    ],
)
def test_cannot_write_as_someone_else(pool: ConnectionPool, statement: str) -> None:
    """Writes for another tenant or user are blocked."""
    user = make_user("orvane", Role.OPERATIONS_MANAGER)
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        user_session(pool, user) as conn,
    ):
        conn.execute(statement)


def test_release_function_checks_the_role(pool: ConnectionPool) -> None:
    """Only an administrator session can change a label."""
    user = make_user("orvane", Role.OPERATIONS_MANAGER)
    with user_session(pool, user) as conn:
        row = conn.execute(
            "SELECT release_document('ORV-CON-001', 'general')"
        ).fetchone()
    assert row == (False,)
