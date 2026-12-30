"""The answer key. It is written by hand and never loaded into the system."""

from datetime import date

from supply_risk.dataset.models import HiddenLink, ScenarioAnswer

SHARED_SUB_SUPPLIER = ScenarioAnswer(
    id="scenario-3",
    title="Taiwan earthquake hits a sub-supplier shared by main and backup",
    tenant_id="orvane",
    as_of=date(2024, 4, 3),
    disrupted_company="Eastcliff Substrates",
    short_component_id="CMP-P1",
    exposed_supplier_parts=("KP-1", "LP-1"),
    exposed_products=("PRD-PRO14",),
    exposed_orders=("CO-1001", "CO-1002", "CO-1003", "CO-1004"),
    orders_at_risk=("CO-1003", "CO-1004"),
    stock_out_date=date(2024, 4, 10),
    rejected_alternative="LP-1",
    recommended_alternative="HP-1",
    hidden_links=(
        HiddenLink(
            sub_supplier="Eastcliff Substrates",
            sub_part="ES-40",
            supplier_part_id="KP-1",
            document_id="ORV-AUD-001",
            quote="KP-1 processors are built on substrate panel ES-40",
        ),
        HiddenLink(
            sub_supplier="Eastcliff Substrates",
            sub_part="ES-40",
            supplier_part_id="LP-1",
            document_id="ORV-AUD-002",
            quote="The sampled LP-1 batch used panel ES-40",
        ),
        HiddenLink(
            sub_supplier="Brennwald Materials",
            sub_part="BR-12",
            supplier_part_id="HP-1",
            document_id="ORV-AUD-003",
            quote="HP-1 processors use panel BR-12",
        ),
    ),
    approved_substitutes=(("LP-1", "KP-1"), ("HP-1", "KP-1")),
)

SCENARIOS = (SHARED_SUB_SUPPLIER,)
