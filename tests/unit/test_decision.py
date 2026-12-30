"""Tests for the outcome rules and the daily quota."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from supply_risk.analysis.notices import stated_days
from supply_risk.investigation.critic import accept_checks
from supply_risk.investigation.decision import decide, duration_cases, missing_checks
from supply_risk.investigation.models import Check, Disruption, Outcome, Review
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
        "notices_read": {"Xco": True},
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


def test_conflicting_delays_need_a_person() -> None:
    """A notice claiming a longer delay changes the result."""
    stated = facts(21) | {"notice_days": {"N1": 42}}
    assert decide(DISRUPTION, stated) == (Outcome.NEEDS_INFORMATION, [])
    cases = duration_cases(DISRUPTION, stated)
    assert [(case["days"], case["outcome"]) for case in cases] == [
        (21, "monitor"),
        (42, "act"),
    ]


@pytest.mark.parametrize(
    ("text", "days"),
    [
        ("We expect to restart in about three weeks.", 21),
        ("Deliveries resume in 10 days.", 10),
        ("We will deliver within 21 days of an order.", None),
    ],
)
def test_stated_delay(text: str, days: int | None) -> None:
    """Only a time until restart counts."""
    assert stated_days(text) == days


def test_critic_requests_are_filtered() -> None:
    """Repeated, unanswerable and premature checks are dropped."""
    review = Review(
        approved=False,
        gaps=[
            Check(tool="stock_cover", argument="C", reason="again"),
            Check(tool="by_product", argument="P", reason="no such tool"),
            Check(tool="find_substitutes", argument="A", reason="too early"),
            Check(tool="search_documents", argument="terms", reason="new"),
        ],
    )
    accepted = accept_checks(
        review,
        {"evidence": [{"id": "1", "call": "stock_cover(C)", "result": ""}]},
        lambda tool, argument: tool != "by_product",
        shortage=False,
    )
    assert accepted == ["search_documents(terms): new"]


def test_daily_quota(tmp_path: Path) -> None:
    """Requests stop at the limit and start again the next day."""
    day = ["2024-04-03"]
    quota = DailyQuota(tmp_path / "u.json", {"m": 1}, today=lambda: day[0])
    quota.take("m")
    with pytest.raises(QuotaExhaustedError):
        quota.take("m")
    day[0] = "2024-04-04"
    quota.take("m")
