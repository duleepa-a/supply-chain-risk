"""Orvane Computers: a fictional laptop maker and the main test tenant."""

from datetime import date
from decimal import Decimal

from supply_risk.dataset.documents.contracts import ContractTerms, build_contract
from supply_risk.dataset.models import TenantData
from supply_risk.dataset.tenants import orvane_parts as parts
from supply_risk.dataset.tenants import orvane_ports as ports
from supply_risk.domain.documents import Document, DocumentCategory, Section
from supply_risk.domain.records import (
    BomLine,
    Component,
    CustomerOrder,
    Product,
    PurchaseOrder,
    StockLevel,
    Supplier,
    SupplierPart,
    SupplierPrice,
)

_NAME = "Orvane Computers"

_KESTREL = Supplier(
    "SUP-KES", "Kestrel Semiconductors", "Penang", "Malaysia", 5.41, 100.33
)
_LUMORA = Supplier("SUP-LUM", "Lumora Devices", "Daejeon", "South Korea", 36.35, 127.38)
_HALVORSEN = Supplier(
    "SUP-HAL", "Halvorsen Microsystems", "Dresden", "Germany", 51.05, 13.74
)
_CORVID = Supplier("SUP-COR", "Corvid Power Cells", "Porto", "Portugal", 41.15, -8.61)

_AVELINE = Supplier("SUP-AVE", "Aveline Displays", "Brno", "Czechia", 49.2, 16.61)

_KP1_PRICE = SupplierPrice("KP-1", Decimal("142.00"), "USD")
_KE2_PRICE = SupplierPrice("KE-2", Decimal("61.50"), "USD")
_LP1_PRICE = SupplierPrice("LP-1", Decimal("149.00"), "USD")
_HP1_PRICE = SupplierPrice("HP-1", Decimal("163.00"), "USD")
_CB7_PRICE = SupplierPrice("CB-7", Decimal("28.40"), "USD")
_AD1_PRICE = SupplierPrice("AD-1", Decimal("54.00"), "USD")

_CONTRACTS = (
    build_contract(
        _NAME,
        _KESTREL,
        (_KP1_PRICE, _KE2_PRICE),
        ContractTerms(
            document_id="ORV-CON-001",
            signed_on=date(2023, 1, 16),
            lead_time_days=21,
            weekly_penalty_percent=4,
            shipping_method="air freight",
        ),
    ),
    build_contract(
        _NAME,
        _LUMORA,
        (_LP1_PRICE,),
        ContractTerms(
            document_id="ORV-CON-002",
            signed_on=date(2023, 5, 8),
            lead_time_days=10,
            weekly_penalty_percent=3,
            shipping_method="air freight",
        ),
    ),
    build_contract(
        _NAME,
        _HALVORSEN,
        (_HP1_PRICE,),
        ContractTerms(
            document_id="ORV-CON-003",
            signed_on=date(2023, 9, 4),
            lead_time_days=12,
            weekly_penalty_percent=2,
            shipping_method="air freight",
        ),
    ),
)

_AUDITS = (
    Document(
        id="ORV-AUD-001",
        title="Supplier Audit: Kestrel Semiconductors",
        category=DocumentCategory.AUDIT,
        issued_on=date(2023, 6, 20),
        supplier_id=_KESTREL.id,
        sections=(
            Section(
                "Quality system",
                "Inspection records were complete for all sampled batches.",
            ),
            Section(
                "Materials and sub-suppliers",
                "KP-1 processors are built on substrate panel ES-40, which "
                "Kestrel buys only from Eastcliff Substrates in Hualien, "
                "Taiwan. KE-2 processors use panels made in Kestrel's own "
                "plant.",
            ),
        ),
    ),
    Document(
        id="ORV-AUD-002",
        title="Supplier Audit: Lumora Devices",
        category=DocumentCategory.AUDIT,
        issued_on=date(2023, 10, 11),
        supplier_id=_LUMORA.id,
        sections=(
            Section(
                "Capacity",
                "Lumora can supply up to 900 LP-1 units a day at short notice.",
            ),
            Section(
                "Incoming materials",
                "The sampled LP-1 batch used panel ES-40 supplied by "
                "Eastcliff Substrates Co., Ltd. No second source is approved.",
            ),
        ),
    ),
    Document(
        id="ORV-AUD-003",
        title="Supplier Audit: Halvorsen Microsystems",
        category=DocumentCategory.AUDIT,
        issued_on=date(2023, 11, 28),
        supplier_id=_HALVORSEN.id,
        sections=(
            Section(
                "Capacity",
                "Halvorsen can supply up to 400 HP-1 units a day.",
            ),
            Section(
                "Incoming materials",
                "HP-1 processors use panel BR-12 from Brennwald Materials in "
                "Graz, Austria.",
            ),
        ),
    ),
)

_OTHER_DOCUMENTS = (
    Document(
        id="ORV-CER-003",
        title="Qualification Certificate: Halvorsen HP-1",
        category=DocumentCategory.CERTIFICATE,
        issued_on=date(2023, 12, 15),
        supplier_id=_HALVORSEN.id,
        sections=(
            Section(
                "Result",
                "HP-1 passed qualification testing for the Orvane Pro 14. "
                "This certificate is valid until 2025-06-30.",
            ),
        ),
    ),
    Document(
        id="ORV-ENG-014",
        title="Engineering Note: Processor Substitutes",
        category=DocumentCategory.ENGINEERING_NOTE,
        issued_on=date(2024, 1, 22),
        sections=(
            Section(
                "Approved substitutes",
                "LP-1 and HP-1 may replace KP-1 in the Orvane Pro 14. HP-1 "
                "needs firmware version 2.3 or later.",
            ),
        ),
    ),
    Document(
        id="ORV-POL-003",
        title="Sourcing Policy",
        category=DocumentCategory.POLICY,
        issued_on=date(2023, 2, 1),
        sections=(
            Section(
                "Unapproved suppliers",
                "Parts may be bought only from suppliers with a valid "
                "qualification certificate or a signed supply contract.",
            ),
            Section(
                "Shared risk",
                "A backup supplier must not depend on the same sub-supplier "
                "as the supplier it replaces.",
            ),
        ),
    ),
    Document(
        id="ORV-NOT-021",
        title="Customer Notice: Eastcliff Substrates",
        category=DocumentCategory.NOTICE,
        issued_on=date(2024, 4, 3),
        sections=(
            Section(
                "Production stopped",
                "Following the earthquake on 3 April 2024, Eastcliff "
                "Substrates has stopped all panel production in Hualien. We "
                "expect to restart in about three weeks.",
            ),
        ),
    ),
)

# The informal email and the formal notice disagree on purpose.
_CONFLICTING_NOTICES = (
    Document(
        id="ORV-EML-007",
        title="Email: Aveline Displays",
        category=DocumentCategory.NOTICE,
        issued_on=date(2024, 4, 2),
        supplier_id=_AVELINE.id,
        sections=(
            Section(
                "Coating line",
                "Our coating line stopped this morning. We expect to restart "
                "in about one week.",
            ),
        ),
    ),
    Document(
        id="ORV-NOT-022",
        title="Formal Notice: Aveline Displays",
        category=DocumentCategory.NOTICE,
        issued_on=date(2024, 4, 3),
        supplier_id=_AVELINE.id,
        sections=(
            Section(
                "Revised estimate",
                "The damage to the coating line is greater than first "
                "reported. We now expect deliveries to resume in three weeks.",
            ),
        ),
    ),
)

ORVANE = TenantData(
    id="orvane",
    name=_NAME,
    suppliers=(
        _KESTREL,
        _LUMORA,
        _HALVORSEN,
        _CORVID,
        _AVELINE,
        *ports.SUPPLIERS,
        *parts.SUPPLIERS,
    ),
    components=(
        Component("CMP-P1", "Performance processor"),
        Component("CMP-E2", "Efficiency processor"),
        Component("CMP-BAT", "Battery pack"),
        Component("CMP-SCR", "Display panel"),
        *ports.COMPONENTS,
        *parts.COMPONENTS,
    ),
    supplier_parts=(
        SupplierPart("KP-1", _KESTREL.id, "CMP-P1"),
        SupplierPart("KE-2", _KESTREL.id, "CMP-E2"),
        SupplierPart("LP-1", _LUMORA.id, "CMP-P1"),
        SupplierPart("HP-1", _HALVORSEN.id, "CMP-P1"),
        SupplierPart("CB-7", _CORVID.id, "CMP-BAT"),
        SupplierPart("AD-1", _AVELINE.id, "CMP-SCR"),
        *ports.SUPPLIER_PARTS,
        *parts.SUPPLIER_PARTS,
    ),
    supplier_prices=(
        _KP1_PRICE,
        _KE2_PRICE,
        _LP1_PRICE,
        _HP1_PRICE,
        _CB7_PRICE,
        _AD1_PRICE,
        *ports.PRICES,
        *parts.PRICES,
    ),
    products=(
        Product("PRD-PRO14", "Orvane Pro 14"),
        Product("PRD-GO11", "Orvane Go 11"),
    ),
    bom_lines=(
        BomLine("PRD-PRO14", "CMP-P1", 1),
        BomLine("PRD-PRO14", "CMP-BAT", 1),
        BomLine("PRD-PRO14", "CMP-SCR", 1),
        BomLine("PRD-PRO14", "CMP-CAM", 1),
        BomLine("PRD-PRO14", "CMP-SPK", 1),
        BomLine("PRD-PRO14", "CMP-CHS", 1),
        BomLine("PRD-PRO14", "CMP-KEY", 1),
        BomLine("PRD-PRO14", "CMP-HNG", 1),
        BomLine("PRD-PRO14", "CMP-USB", 1),
        BomLine("PRD-GO11", "CMP-E2", 1),
        BomLine("PRD-GO11", "CMP-BAT", 1),
    ),
    stock_levels=(
        StockLevel("CMP-P1", "Rotterdam", 4200, 600),
        StockLevel("CMP-E2", "Rotterdam", 18000, 300),
        StockLevel("CMP-BAT", "Rotterdam", 27000, 900),
        StockLevel("CMP-SCR", "Rotterdam", 6000, 600),
        *ports.STOCK,
        *parts.STOCK,
    ),
    purchase_orders=(
        PurchaseOrder("PO-5001", "KP-1", 12_600, date(2024, 4, 24)),
        PurchaseOrder("PO-5002", "CB-7", 9_000, date(2024, 4, 19)),
    ),
    customer_orders=(
        CustomerOrder(
            "CO-1001", "Fernhill University", "PRD-PRO14", 1_800, date(2024, 4, 8)
        ),
        CustomerOrder(
            "CO-1002", "Bramley Health", "PRD-PRO14", 2_000, date(2024, 4, 12)
        ),
        CustomerOrder(
            "CO-1003", "Northmoor Council", "PRD-PRO14", 2_600, date(2024, 4, 19)
        ),
        CustomerOrder(
            "CO-1004", "Ashdown Retail", "PRD-PRO14", 3_000, date(2024, 4, 26)
        ),
        CustomerOrder(
            "CO-1005", "Larkfield Schools", "PRD-GO11", 1_200, date(2024, 4, 18)
        ),
    ),
    documents=_CONTRACTS
    + _AUDITS
    + _OTHER_DOCUMENTS
    + _CONFLICTING_NOTICES
    + ports.DOCUMENTS
    + parts.DOCUMENTS,
    shipments=ports.SHIPMENTS,
    freight_options=ports.FREIGHT + parts.FREIGHT,
)
