"""Structures that hold one tenant's data and the hidden answer key."""

from dataclasses import dataclass
from datetime import date

from supply_risk.domain.documents import Document
from supply_risk.domain.records import (
    BomLine,
    Component,
    CustomerOrder,
    FreightOption,
    Product,
    PurchaseOrder,
    Shipment,
    StockLevel,
    Supplier,
    SupplierPart,
    SupplierPrice,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class TenantData:
    """All records and documents of one company.

    Record fields share their names with the database tables they fill.
    """

    id: str
    name: str
    suppliers: tuple[Supplier, ...]
    components: tuple[Component, ...]
    supplier_parts: tuple[SupplierPart, ...]
    supplier_prices: tuple[SupplierPrice, ...]
    products: tuple[Product, ...]
    bom_lines: tuple[BomLine, ...]
    stock_levels: tuple[StockLevel, ...]
    purchase_orders: tuple[PurchaseOrder, ...]
    customer_orders: tuple[CustomerOrder, ...]
    documents: tuple[Document, ...]
    shipments: tuple[Shipment, ...] = ()
    freight_options: tuple[FreightOption, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class HiddenLink:
    """A dependency that appears only in document text."""

    sub_supplier: str
    sub_part: str
    supplier_part_id: str
    document_id: str
    quote: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ScenarioAnswer:
    """The correct result of one disruption scenario."""

    id: str
    title: str
    tenant_id: str
    as_of: date
    disrupted_company: str
    short_component_id: str
    exposed_supplier_parts: tuple[str, ...]
    exposed_products: tuple[str, ...]
    exposed_orders: tuple[str, ...]
    orders_at_risk: tuple[str, ...]
    stock_out_date: date
    rejected_alternative: str
    recommended_alternative: str
    hidden_links: tuple[HiddenLink, ...]
    approved_substitutes: tuple[tuple[str, str], ...]
