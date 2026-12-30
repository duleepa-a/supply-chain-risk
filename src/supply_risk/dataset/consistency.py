"""Checks that records, documents and the answer key agree."""

from supply_risk.analysis.stock import orders_at_risk, stock_out_date
from supply_risk.dataset.models import HiddenLink, ScenarioAnswer, TenantData


def find_problems(tenant: TenantData, scenario: ScenarioAnswer) -> list[str]:
    """Return every disagreement between a tenant's data and an answer."""
    problems = _check_impact(tenant, scenario)
    for link in scenario.hidden_links:
        problems += _check_hidden_link(tenant, link)
    return problems


def _check_hidden_link(tenant: TenantData, link: HiddenLink) -> list[str]:
    """Check that a link is in its document but not in business records."""
    problems = []
    texts = {document.id: document.text for document in tenant.documents}
    if link.quote not in texts.get(link.document_id, ""):
        problems.append(f"{link.document_id} does not contain: {link.quote}")

    records = _records_text(tenant)
    for hidden_name in (link.sub_supplier, link.sub_part):
        if hidden_name in records:
            problems.append(f"{hidden_name} must not appear in business records")
    return problems


def _check_impact(tenant: TenantData, scenario: ScenarioAnswer) -> list[str]:
    """Check that expected impact matches a fresh calculation."""
    component = scenario.short_component_id
    lines = [line for line in tenant.bom_lines if line.component_id == component]
    products = {line.product_id for line in lines}
    orders = [order for order in tenant.customer_orders if order.product_id in products]
    disrupted = {
        link.supplier_part_id
        for link in scenario.hidden_links
        if link.sub_supplier == scenario.disrupted_company
    }
    stock = next(item for item in tenant.stock_levels if item.component_id == component)
    per_product = max(line.quantity for line in lines)

    comparisons = {
        "supplier parts": (set(scenario.exposed_supplier_parts), disrupted),
        "products": (set(scenario.exposed_products), products),
        "orders": (set(scenario.exposed_orders), {order.id for order in orders}),
        "orders at risk": (
            set(scenario.orders_at_risk),
            set(orders_at_risk(orders, stock.usable_units, per_product)),
        ),
        "stock-out date": (
            scenario.stock_out_date,
            stock_out_date(scenario.as_of, stock.usable_units, stock.daily_usage),
        ),
    }
    return [
        f"{scenario.id} {name}: expected {expected}, calculated {actual}"
        for name, (expected, actual) in comparisons.items()
        if expected != actual
    ]


def _records_text(tenant: TenantData) -> str:
    """Return all business records as text, without documents."""
    return repr(
        (
            tenant.suppliers,
            tenant.components,
            tenant.supplier_parts,
            tenant.products,
            tenant.purchase_orders,
            tenant.customer_orders,
        )
    )
