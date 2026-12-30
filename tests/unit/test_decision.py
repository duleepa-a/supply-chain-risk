"""Tests for the outcome rules and the daily quota."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from supply_risk.investigation.decision import decide, missing_checks
from supply_risk.investigation.models import Disruption, Outcome
from supply_risk.llm.quota import DailyQuota, QuotaExhaustedError

DISRUPTION = Disruption(company="Xco", duration_days=21, as_of=date(2024, 4, 3))


def facts(days_cover: int = 7, **candidate: object) -> dict[str, Any]:
    """Build complete facts with one candidate."""
    info = {
        "component": "C",
        "qualified": True,
        "replaces": ["A"],
        "shared_with_replaced": [],
    } | candidate
    return {
        "traced": {"Xco": True},
        "exposed": {"A": "C"},
        "stock": {"C": {"days_cover": days_cover}},
        "substitutes": {"A": ["B"]},
        "candidates": {"B": info},
    }


def test_enough_stock_means_monitor() -> None:
    """Cover equal to the delay is enough."""
    assert decide(DISRUPTION, facts(21)) == (Outcome.MONITOR, [])


def test_shortage_with_a_usable_part_means_act() -> None:
    """A qualified independent substitute is recommended."""
    assert decide(DISRUPTION, facts()) == (Outcome.ACT, ["B"])


@pytest.mark.parametrize(
    "change",
    [
        {"qualified": False},
        {"shared_with_replaced": ["Y"]},
        {"replaces": []},
    ],
)
def test_unusable_part_is_not_recommended(change: dict[str, object]) -> None:
    """Each rule alone rejects a candidate."""
    assert decide(DISRUPTION, facts(**change)) == (Outcome.NEEDS_INFORMATION, [])


def test_skipped_check_blocks_an_outcome() -> None:
    """A candidate that was found must also be checked."""
    incomplete = facts() | {"candidates": {}}
    assert missing_checks(DISRUPTION, incomplete) == ["Check candidate B"]
    assert decide(DISRUPTION, incomplete)[0] is Outcome.NEEDS_INFORMATION


def test_daily_quota(tmp_path: Path) -> None:
    """Requests stop at the limit and start again the next day."""
    day = ["2024-04-03"]
    quota = DailyQuota(tmp_path / "u.json", {"m": 1}, today=lambda: day[0])
    quota.take("m")
    with pytest.raises(QuotaExhaustedError):
        quota.take("m")
    day[0] = "2024-04-04"
    quota.take("m")
