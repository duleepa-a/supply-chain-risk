"""Tests for stock calculations."""

from datetime import date

import pytest

from supply_risk.analysis.stock import days_of_cover, orders_at_risk, stock_out_date
from supply_risk.domain.records import CustomerOrder


def make_order(order_id: str, units: int, day: int) -> CustomerOrder:
    """Create an order due on a day in April 2024."""
    return CustomerOrder(order_id, "Customer", "PRD", units, date(2024, 4, day))


def test_days_of_cover_counts_full_days_only() -> None:
    """A partly covered day does not count."""
    assert days_of_cover(4_200, 600) == 7
    assert days_of_cover(4_199, 600) == 6


@pytest.mark.parametrize(("stock", "usage"), [(100, 0), (100, -5), (-1, 5)])
def test_invalid_stock_input_is_rejected(stock: int, usage: int) -> None:
    """Impossible figures raise an error instead of a wrong answer."""
    with pytest.raises(ValueError, match="must"):
        days_of_cover(stock, usage)


def test_stock_out_date() -> None:
    """The date is counted from the scenario's own day."""
    assert stock_out_date(date(2024, 4, 3), 4_200, 600) == date(2024, 4, 10)


def test_orders_are_served_by_due_date() -> None:
    """Input order does not matter, and an exact fit is not at risk."""
    orders = [make_order("late", 10, 20), make_order("early", 100, 5)]
    assert orders_at_risk(orders, 100) == ["late"]


def test_orders_use_units_per_product() -> None:
    """Products needing two parts use stock twice as fast."""
    orders = [make_order("a", 50, 5), make_order("b", 1, 6)]
    assert orders_at_risk(orders, 100, units_per_product=2) == ["b"]
