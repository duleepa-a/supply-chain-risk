"""Tests for caching rules, routing and prices."""

import pytest

from supply_risk.answers.routing import choose_tier
from supply_risk.caching.signature import signature
from supply_risk.llm.models import Tier
from supply_risk.llm.pricing import cost_usd

SUPPLIERS = {"Kestrel Semiconductors", "Lumora Devices"}


def test_paraphrases_share_a_signature() -> None:
    """The same subject in other words matches."""
    first = signature("What is Kestrel's lead time?", SUPPLIERS)
    second = signature("How long does Kestrel take to deliver?", SUPPLIERS)
    assert first and first == second


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("What is Kestrel's lead time?", "What is Lumora's lead time?"),
        ("What is the price of KP-1?", "What is the price of KE-2?"),
        ("Which parts are approved substitutes?",
         "Which parts are not approved substitutes?"),
    ],
)  # fmt: skip
def test_different_subjects_never_match(first: str, second: str) -> None:
    """Names, part codes and negations are kept apart."""
    assert signature(first, SUPPLIERS) != signature(second, SUPPLIERS)


@pytest.mark.parametrize(
    "question",
    [
        "How much stock of CMP-P1 is left?",
        "What is the status of shipment 12?",
        "Should we replace Kestrel?",
        "Tell me about Kestrel",
    ],
)
def test_live_and_unclear_questions_are_not_cached(question: str) -> None:
    """Changing data, advice and unknown topics skip the cache."""
    assert signature(question, SUPPLIERS) is None


def test_routing() -> None:
    """Comparisons and several subjects need the large model."""
    assert choose_tier("What is the lead time?", {"kestrel"}) is Tier.SMALL
    assert choose_tier("Compare the lead times", set()) is Tier.LARGE
    assert choose_tier("Lead times?", {"kestrel", "lumora"}) is Tier.LARGE


def test_list_price() -> None:
    """Cost follows the token counts."""
    assert cost_usd("gemini-3.1-flash-lite", 1_000_000, 0) == 0.25
    assert cost_usd("unknown", 1_000, 1_000) == 0
