"""Tests for fact verification and name matching."""

import pytest

from supply_risk.graph.extraction import Dependency, verify
from supply_risk.graph.names import normalize_name, similar_pairs
from supply_risk.knowledge.models import Passage

PASSAGE = Passage(
    "DOC", 0, "Audit", "Materials", "KP-1 uses panel ES-40 from Acme Ltd.", "general"
)
GOOD = {
    "supplier_part": "KP-1",
    "sub_part": "ES-40",
    "sub_supplier": "Acme Ltd",
    "passage": 0,
    "quote": "KP-1 uses  panel ES-40",
}


def check(**changes: object) -> int:
    """Return how many facts survive after changing the good one."""
    fact = Dependency(**(GOOD | changes))
    return len(verify([fact], [PASSAGE], {"KP-1"}))


def test_supported_fact_is_kept() -> None:
    """Spacing differences in a quote are ignored."""
    assert check() == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"quote": "KP-1 is made only by Acme"},
        {"quote": " "},
        {"passage": 3},
        {"supplier_part": "ZZ-9"},
        {"sub_supplier": "Invented Industries"},
        {"sub_part": "XX-1"},
    ],
)
def test_unsupported_fact_is_dropped(changes: dict[str, object]) -> None:
    """Invented quotes, parts and companies never reach the graph."""
    assert check(**changes) == 0


def test_legal_suffixes_are_ignored() -> None:
    """The same company written two ways matches."""
    assert normalize_name("Eastcliff Substrates Co., Ltd.") == normalize_name(
        "eastcliff substrates"
    )


def test_similar_names_are_only_flagged() -> None:
    """Near matches are reported, and different names are not."""
    names = ["eastcliff substrates", "eastclif substrates", "brennwald materials"]
    assert similar_pairs(names) == [("eastclif substrates", "eastcliff substrates")]
