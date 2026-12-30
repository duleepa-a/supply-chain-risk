"""Builds supply contracts from the same records the database uses."""

from dataclasses import dataclass
from datetime import date

from supply_risk.access.models import Label
from supply_risk.domain.documents import Document, DocumentCategory, Section
from supply_risk.domain.records import Supplier, SupplierPrice


@dataclass(frozen=True, slots=True, kw_only=True)
class ContractTerms:
    """Terms that differ between contracts."""

    document_id: str
    signed_on: date
    lead_time_days: int
    weekly_penalty_percent: int
    shipping_method: str


def build_contract(
    buyer: str,
    supplier: Supplier,
    prices: tuple[SupplierPrice, ...],
    terms: ContractTerms,
) -> Document:
    """Build a contract with general and restricted sections."""
    parts = ", ".join(price.supplier_part_id for price in prices)
    price_list = " ".join(
        f"The unit price of {price.supplier_part_id} is "
        f"{price.currency} {price.unit_price}."
        for price in prices
    )
    return Document(
        id=terms.document_id,
        title=f"Supply Contract: {supplier.name} and {buyer}",
        category=DocumentCategory.CONTRACT,
        issued_on=terms.signed_on,
        supplier_id=supplier.id,
        sections=(
            Section(
                "1. Delivery schedule",
                f"{supplier.name} will deliver {parts} within "
                f"{terms.lead_time_days} days of receiving an order.",
            ),
            Section(
                "2. Shipping terms",
                f"Goods are shipped by {terms.shipping_method} from "
                f"{supplier.city}, {supplier.country}.",
            ),
            Section("3. Unit prices", price_list, Label.PRICING),
            Section(
                "4. Late-delivery penalties",
                f"For each full week of delay, {supplier.name} will credit "
                f"{terms.weekly_penalty_percent} percent of the order value.",
                Label.PRICING,
            ),
        ),
    )
