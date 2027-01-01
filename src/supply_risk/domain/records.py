"""Business records, as a company's own systems would hold them."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Supplier:
    """A company that sells parts to the tenant."""

    id: str
    name: str
    city: str
    country: str
    latitude: float
    longitude: float


@dataclass(frozen=True, slots=True)
class Component:
    """A generic part used in products, whoever supplies it."""

    id: str
    name: str


@dataclass(frozen=True, slots=True)
class SupplierPart:
    """One supplier's version of a component."""

    id: str
    supplier_id: str
    component_id: str


@dataclass(frozen=True, slots=True)
class SupplierPrice:
    """Agreed price of a supplier part."""

    supplier_part_id: str
    unit_price: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class Product:
    """An item the tenant makes and sells."""

    id: str
    name: str


@dataclass(frozen=True, slots=True)
class BomLine:
    """Quantity of a component needed to build one product."""

    product_id: str
    component_id: str
    quantity: int


@dataclass(frozen=True, slots=True)
class StockLevel:
    """Usable stock of a component and how fast it is consumed."""

    component_id: str
    warehouse: str
    usable_units: int
    daily_usage: int


@dataclass(frozen=True, slots=True)
class PurchaseOrder:
    """Parts ordered from a supplier but not yet received."""

    id: str
    supplier_part_id: str
    units: int
    due_date: date


@dataclass(frozen=True, slots=True)
class CustomerOrder:
    """Products promised to a customer."""

    id: str
    customer_name: str
    product_id: str
    units: int
    due_date: date


@dataclass(frozen=True, slots=True)
class Shipment:
    """Parts that left the supplier and have not arrived.

    A held shipment is still waiting at its origin port.
    """

    id: str
    supplier_part_id: str
    units: int
    origin_port: str
    status: str
    transit_days: int


@dataclass(frozen=True, slots=True)
class FreightOption:
    """One way to move a held shipment or a new order."""

    id: str
    reference: str
    method: str
    via: str
    transit_days: int
    cost_usd: int
