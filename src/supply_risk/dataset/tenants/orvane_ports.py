"""Orvane suppliers that ship by sea, for the port closure cases."""

from datetime import date
from decimal import Decimal

from supply_risk.dataset.documents.common import build_audit, build_notice
from supply_risk.dataset.documents.contracts import ContractTerms, build_contract
from supply_risk.domain.documents import Document
from supply_risk.domain.records import (
    Component,
    FreightOption,
    Shipment,
    StockLevel,
    Supplier,
    SupplierPart,
    SupplierPrice,
)

_NAME = "Orvane Computers"

_MARLOW = Supplier("SUP-MAR", "Marlow Optics", "Kaohsiung", "Taiwan", 22.63, 120.30)
_SORREL = Supplier("SUP-SOR", "Sorrel Acoustics", "Busan", "South Korea", 35.18, 129.08)
_PENHALLOW = Supplier("SUP-PEN", "Penhallow Metals", "Hamburg", "Germany", 53.55, 9.99)

SUPPLIERS = (_MARLOW, _SORREL, _PENHALLOW)
COMPONENTS = (
    Component("CMP-CAM", "Camera module"),
    Component("CMP-SPK", "Speaker set"),
    Component("CMP-CHS", "Chassis"),
)
SUPPLIER_PARTS = (
    SupplierPart("CM-5", _MARLOW.id, "CMP-CAM"),
    SupplierPart("SP-3", _SORREL.id, "CMP-SPK"),
    SupplierPart("CH-2", _PENHALLOW.id, "CMP-CHS"),
)
_CM5_PRICE = SupplierPrice("CM-5", Decimal("11.20"), "USD")
_SP3_PRICE = SupplierPrice("SP-3", Decimal("6.40"), "USD")
_CH2_PRICE = SupplierPrice("CH-2", Decimal("33.00"), "USD")
PRICES = (_CM5_PRICE, _SP3_PRICE, _CH2_PRICE)
STOCK = (
    StockLevel("CMP-CAM", "Rotterdam", 9_000, 600),
    StockLevel("CMP-SPK", "Rotterdam", 36_000, 600),
    StockLevel("CMP-CHS", "Rotterdam", 4_800, 600),
)
SHIPMENTS = (
    Shipment("SHP-7001", "CM-5", 9_000, "Port of Kaohsiung", "held", 28),
    Shipment("SHP-7002", "SP-3", 12_000, "Port of Busan", "held", 30),
    Shipment("SHP-7003", "CH-2", 6_000, "Port of Hamburg", "held", 3),
)
FREIGHT = (
    FreightOption("FR-101", "SHP-7001", "air", "Taoyuan airport", 6, 38_000),
    FreightOption("FR-102", "SHP-7001", "air charter", "Taipei", 4, 61_000),
    FreightOption("FR-103", "SHP-7001", "sea", "Port of Taipei", 33, 3_000),
    FreightOption("FR-201", "SHP-7002", "air", "Incheon airport", 5, 27_000),
    FreightOption("FR-301", "SHP-7003", "sea", "Bremerhaven", 10, 4_000),
    FreightOption("FR-302", "SHP-7003", "barge", "Kiel canal", 9, 6_500),
)


def _contract(
    document_id: str, supplier: Supplier, price: SupplierPrice, lead_days: int
) -> Document:
    """Build a sea freight contract."""
    terms = ContractTerms(
        document_id=document_id,
        signed_on=date(2023, 7, 10),
        lead_time_days=lead_days,
        weekly_penalty_percent=2,
        shipping_method="sea freight",
    )
    return build_contract(_NAME, supplier, (price,), terms)


DOCUMENTS = (
    _contract("ORV-CON-004", _MARLOW, _CM5_PRICE, 42),
    _contract("ORV-CON-005", _SORREL, _SP3_PRICE, 40),
    _contract("ORV-CON-006", _PENHALLOW, _CH2_PRICE, 9),
    build_audit(
        "ORV-AUD-004",
        _MARLOW,
        date(2023, 9, 18),
        ("Capacity", "Marlow can build up to 900 CM-5 modules a day."),
        ("Site", "Finished modules are stored at the Kaohsiung plant until booked."),
    ),
    build_audit(
        "ORV-AUD-005",
        _PENHALLOW,
        date(2023, 10, 2),
        ("Quality system", "Two minor findings on surface finish were closed."),
    ),
    build_notice(
        "ORV-NOT-031",
        "Port Notice: Port of Kaohsiung",
        date(2024, 7, 24),
        "Typhoon Gaemi has closed the Port of Kaohsiung to all sailings. We expect "
        "operations to resume in about seven days. Taoyuan airport is open.",
    ),
    build_notice(
        "ORV-NOT-032",
        "Port Notice: Port of Busan",
        date(2024, 4, 3),
        "A crane failure has halted loading. We expect loading to resume in five days.",
    ),
    build_notice(
        "ORV-NOT-033",
        "Port Notice: Port of Hamburg",
        date(2024, 4, 3),
        "Industrial action has closed all container terminals. We expect work to "
        "resume in ten days.",
    ),
)
