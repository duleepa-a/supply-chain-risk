"""Read-only queries on business records.

Queries carry no tenant filter: the database adds it to every one.
"""

from psycopg import Connection
from psycopg.rows import class_row

from supply_risk.domain.records import CustomerOrder, StockLevel, SupplierPrice


def list_stock_levels(conn: Connection) -> list[StockLevel]:
    """Return current stock of every component."""
    with conn.cursor(row_factory=class_row(StockLevel)) as cursor:
        return cursor.execute(
            "SELECT component_id, warehouse, usable_units, daily_usage "
            "FROM stock_levels ORDER BY component_id, warehouse"
        ).fetchall()


def list_supplier_prices(conn: Connection) -> list[SupplierPrice]:
    """Return the agreed price of every supplier part."""
    with conn.cursor(row_factory=class_row(SupplierPrice)) as cursor:
        return cursor.execute(
            "SELECT supplier_part_id, unit_price, currency "
            "FROM supplier_prices ORDER BY supplier_part_id"
        ).fetchall()


def list_customer_orders(conn: Connection) -> list[CustomerOrder]:
    """Return open customer orders, earliest due first."""
    with conn.cursor(row_factory=class_row(CustomerOrder)) as cursor:
        return cursor.execute(
            "SELECT id, customer_name, product_id, units, due_date "
            "FROM customer_orders ORDER BY due_date, id"
        ).fetchall()
