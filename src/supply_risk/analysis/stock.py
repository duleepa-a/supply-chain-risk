"""Stock calculations. These are plain code so no model can invent numbers."""

from collections.abc import Iterable
from datetime import date, timedelta

from supply_risk.domain.records import CustomerOrder


def days_of_cover(usable_units: int, daily_usage: int) -> int:
    """Return how many full days the stock will last."""
    if usable_units < 0 or daily_usage <= 0:
        raise ValueError("Stock must not be negative and usage must be positive")
    return usable_units // daily_usage


def stock_out_date(as_of: date, usable_units: int, daily_usage: int) -> date:
    """Return the first day that stock cannot cover full usage."""
    return as_of + timedelta(days=days_of_cover(usable_units, daily_usage))


def orders_at_risk(
    orders: Iterable[CustomerOrder], usable_units: int, units_per_product: int = 1
) -> list[str]:
    """Return orders the stock cannot fill, serving the earliest due first."""
    remaining = usable_units
    at_risk = []
    for order in sorted(orders, key=lambda item: (item.due_date, item.id)):
        remaining -= order.units * units_per_product
        if remaining < 0:
            at_risk.append(order.id)
    return at_risk
