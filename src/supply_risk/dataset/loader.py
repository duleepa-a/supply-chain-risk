"""Loads tenant records and documents into the database."""

from collections.abc import Sequence
from dataclasses import astuple, fields
from pathlib import Path
from typing import Any

from psycopg import Connection, sql

from supply_risk.access.models import Role
from supply_risk.access.passwords import hash_password
from supply_risk.dataset.models import TenantData
from supply_risk.domain.documents import Document
from supply_risk.knowledge.embeddings import Embedder
from supply_risk.knowledge.ingestion import index_pdf
from supply_risk.knowledge.store import DocumentInfo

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
    "shipments",
    "freight_options",
)


def load_tenant(
    conn: Connection,
    tenant: TenantData,
    demo_password: str,
    embedder: Embedder,
    pdf_folder: Path,
) -> None:
    """Insert one company with its users, records and documents."""
    conn.execute(
        "INSERT INTO tenants (id, name) VALUES (%s, %s)", [tenant.id, tenant.name]
    )
    _insert_users(conn, tenant.id, demo_password)
    for table in _RECORD_TABLES:
        _insert_records(conn, table, tenant.id, getattr(tenant, table))
    for document in tenant.documents:
        data = (pdf_folder / document.file_name).read_bytes()
        index_pdf(conn, embedder, tenant.id, _describe(document), data)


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


def _describe(document: Document) -> DocumentInfo:
    """Return the details stored beside a document's chunks."""
    return DocumentInfo(
        id=document.id,
        title=document.title,
        category=document.category.value,
        label=document.label.value,
        supplier_id=document.supplier_id,
        issued_on=document.issued_on,
        file_name=document.file_name,
    )
