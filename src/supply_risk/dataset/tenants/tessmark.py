"""Tessmark Appliances: a second fictional tenant used to prove isolation.

It buys from Kestrel too, because a shared supplier is where data is most
likely to leak between companies.
"""

from datetime import date
from decimal import Decimal

from supply_risk.dataset.documents.contracts import ContractTerms, build_contract
from supply_risk.dataset.models import TenantData
from supply_risk.domain.documents import Document, DocumentCategory, Section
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

_NAME = "Tessmark Appliances"

_KESTREL = Supplier(
    "SUP-KES", "Kestrel Semiconductors", "Penang", "Malaysia", 5.41, 100.33
)
_KC3_PRICE = SupplierPrice("KC-3", Decimal("9.80"), "USD")

TESSMARK = TenantData(
    id="tessmark",
    name=_NAME,
    suppliers=(_KESTREL,),
    components=(Component("CMP-CTL", "Oven controller chip"),),
    supplier_parts=(SupplierPart("KC-3", _KESTREL.id, "CMP-CTL"),),
    supplier_prices=(_KC3_PRICE,),
    products=(Product("PRD-OVEN60", "Tessmark Oven 60"),),
    bom_lines=(BomLine("PRD-OVEN60", "CMP-CTL", 2),),
    stock_levels=(StockLevel("CMP-CTL", "Leipzig", 8_000, 400),),
    purchase_orders=(PurchaseOrder("PO-5001", "KC-3", 6_000, date(2024, 4, 22)),),
    customer_orders=(
        CustomerOrder(
            "CO-1001", "Pinegate Homes", "PRD-OVEN60", 900, date(2024, 4, 15)
        ),
        CustomerOrder(
            "CO-1002", "Waverly Kitchens", "PRD-OVEN60", 1_100, date(2024, 4, 29)
        ),
    ),
    # The same ID as an Orvane shipment, on purpose.
    shipments=(Shipment("SHP-7001", "KC-3", 2_000, "Port of Penang", "held", 35),),
    freight_options=(
        FreightOption("FR-101", "SHP-7001", "sea", "Port Klang", 38, 5_000),
    ),
    documents=(
        build_contract(
            _NAME,
            _KESTREL,
            (_KC3_PRICE,),
            ContractTerms(
                document_id="TES-CON-001",
                signed_on=date(2023, 3, 13),
                lead_time_days=18,
                weekly_penalty_percent=6,
                shipping_method="sea freight",
            ),
        ),
        Document(
            id="TES-AUD-001",
            title="Supplier Audit: Kestrel Semiconductors",
            category=DocumentCategory.AUDIT,
            issued_on=date(2023, 8, 2),
            supplier_id=_KESTREL.id,
            sections=(
                Section(
                    "Materials and sub-suppliers",
                    "KC-3 controller chips use panels made in Kestrel's own "
                    "plant in Penang.",
                ),
            ),
        ),
    ),
)
