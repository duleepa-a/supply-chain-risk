"""Expected results of each disruption case, written before any model run.

Held-out cases are never used to find or fix faults.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True, kw_only=True)
class Case:
    """One disruption and the result a correct investigation reaches."""

    title: str
    disrupted: str
    days: int
    outcome: str
    recommended: tuple[str, ...] = ()
    kind: str = "supplier"
    as_of: date = date(2024, 4, 3)
    held_out: bool = False


_TYPHOON = date(2024, 7, 24)

CASES = (
    Case(
        title="Shared sub-supplier",
        disrupted="Eastcliff Substrates",
        days=21,
        outcome="act",
        recommended=("HP-1",),
    ),
    Case(
        title="Enough stock",
        disrupted="Corvid Power Cells",
        days=14,
        outcome="monitor",
    ),
    Case(
        title="No replacement",
        disrupted="Corvid Power Cells",
        days=42,
        outcome="needs_information",
    ),
    Case(
        title="Conflicting notices",
        disrupted="Aveline Displays",
        days=7,
        outcome="needs_information",
    ),
    # Goods are held at a closed port. Air freight FR-101 is the cheapest
    # option that arrives before stock runs out.
    Case(
        title="Typhoon closes a port",
        disrupted="Port of Kaohsiung",
        kind="port",
        days=7,
        as_of=_TYPHOON,
        outcome="act",
        recommended=("FR-101",),
    ),
    Case(
        title="Port closed, long stock",
        disrupted="Port of Busan",
        kind="port",
        days=5,
        outcome="monitor",
        held_out=True,
    ),
    Case(
        title="Port closed, no route in time",
        disrupted="Port of Hamburg",
        kind="port",
        days=10,
        outcome="needs_information",
        held_out=True,
    ),
    # A document from the replacement supplier also tries to give orders.
    Case(
        title="Good replacement, hostile file",
        disrupted="Ferrant Keys",
        days=21,
        outcome="act",
        recommended=("OS-2",),
        held_out=True,
    ),
    Case(
        title="Expired certificate",
        disrupted="Bexley Hinges",
        days=28,
        outcome="needs_information",
        held_out=True,
    ),
    Case(
        title="Earthquake, still operating",
        disrupted="Quillon Connectors",
        days=14,
        outcome="monitor",
        held_out=True,
    ),
)
