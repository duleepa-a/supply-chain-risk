"""Loads tenant data into the database."""

from collections.abc import Sequence
from dataclasses import astuple, fields
from typing import Any

from psycopg import Connection, sql

from supply_risk.access.models import Role
from supply_risk.access.passwords import hash_password
from supply_risk.dataset.models import TenantData
from supply_risk.domain.documents import Document

# Parents come before children so foreign keys are satisfied.
_RECORD_TABLES = (
    "suppliers",
    "components",
    "supplier_parts",
    "supplier_prices",
    "products",
    "bom_lines",
    "stock_levels",
    "purchase_orders",
    "customer_orders",
)


def load_tenant(conn: Connection, tenant: TenantData, demo_password: str) -> None:
    """Insert one company with its users, records and documents."""
    conn.execute(
        "INSERT INTO tenants (id, name) VALUES (%s, %s)", [tenant.id, tenant.name]
    )
    _insert_users(conn, tenant.id, demo_password)
    for table in _RECORD_TABLES:
        _insert_records(conn, table, tenant.id, getattr(tenant, table))
    _insert_documents(conn, tenant.id, tenant.documents)


def _insert_users(conn: Connection, tenant_id: str, password: str) -> None:
    """Insert one demo user for every role."""
    rows = [
        (f"{role.value}@{tenant_id}.example", tenant_id, role, hash_password(password))
        for role in Role
    ]
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO users (email, tenant_id, role, password_hash) "
            "VALUES (%s, %s, %s, %s)",
            rows,
        )


def _insert_records(
    conn: Connection, table: str, tenant_id: str, records: Sequence[Any]
) -> None:
    """Insert dataclass records into the table with matching columns."""
    if not records:
        return
    columns = ["tenant_id", *(field.name for field in fields(records[0]))]
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
    )
    with conn.cursor() as cursor:
        cursor.executemany(query, [(tenant_id, *astuple(item)) for item in records])


def _insert_documents(
    conn: Connection, tenant_id: str, documents: Sequence[Document]
) -> None:
    """Insert document details. The text itself is indexed separately."""
    rows = [
        (
            tenant_id,
            item.id,
            item.title,
            item.category,
            item.label,
            item.supplier_id,
            item.issued_on,
            item.file_name,
        )
        for item in documents
    ]
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO documents (tenant_id, id, title, category, label, "
            "supplier_id, issued_on, file_name) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            rows,
        )
