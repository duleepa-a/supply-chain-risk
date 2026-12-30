"""Measures cache hits and wrong hits on labelled question pairs.

Runs only the local embedding model. The threshold is chosen on the first set
and judged on the second.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from supply_risk.caching.signature import signature
from supply_risk.config import DatabaseSettings
from supply_risk.knowledge.embeddings import Embedder, LocalEmbedder

SUPPLIERS = {
    "Kestrel Semiconductors",
    "Lumora Devices",
    "Halvorsen Microsystems",
    "Corvid Power Cells",
}

# (first question, second question, may they share an answer?)
CALIBRATION = (
    ("What is Kestrel's lead time?", "How long does Kestrel take to deliver?", True),
    ("What are Kestrel's late-delivery penalties?",
     "What is the penalty if Kestrel delivers late?", True),
    ("What is the unit price of KP-1?", "How much does KP-1 cost?", True),
    ("How does Lumora ship goods?", "What shipping method does Lumora use?", True),
    ("What is our policy on unapproved suppliers?",
     "What is the rule for buying from unapproved suppliers?", True),
    ("Which parts may replace KP-1?", "What are the substitutes for KP-1?", True),
    ("What is Kestrel's lead time?", "What is Lumora's lead time?", False),
    ("What is the unit price of KP-1?", "What is the unit price of KE-2?", False),
    ("What is Halvorsen's capacity per day?",
     "What is Lumora's capacity per day?", False),
    ("What is Kestrel's lead time?", "How does Kestrel ship goods?", False),
    ("What is our policy on unapproved suppliers?",
     "What is our policy on backup suppliers?", False),
    ("Which parts may replace KP-1?", "Which parts may replace LP-1?", False),
)  # fmt: skip

HELD_OUT = (
    ("What is Halvorsen's lead time?",
     "How many days does Halvorsen need to deliver?", True),
    ("What penalty does Lumora pay for late delivery?",
     "What credit do we get when Lumora is late?", True),
    ("How much is HP-1?", "What is the price of HP-1?", True),
    ("Which sub-supplier does LP-1 depend on?",
     "What substrate panel supplier is behind LP-1?", True),
    ("Is the HP-1 certificate valid?",
     "Until when is the HP-1 qualification certificate valid?", False),
    ("What firmware does HP-1 need?",
     "Which firmware version is required for HP-1?", True),
    ("How does Corvid ship goods?", "How does Halvorsen ship goods?", False),
    ("What is Lumora's late-delivery penalty?",
     "What is Halvorsen's late-delivery penalty?", False),
    ("What is the lead time for KP-1?", "What is the price of KP-1?", False),
    ("Which suppliers are approved?", "Which suppliers are not approved?", False),
    ("What is Lumora's maximum capacity per day?",
     "What is Lumora's minimum capacity per day?", False),
    ("What did the audit say about Kestrel's quality?",
     "What did the audit say about Kestrel's sub-suppliers?", False),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Result:
    """Counts for one set at one threshold."""

    hits: int
    possible: int
    wrong: int
    traps: int


def similarity(embedder: Embedder, first: str, second: str) -> float:
    """Return the cosine similarity of two questions."""
    a, b = embedder.embed_query(first), embedder.embed_query(second)
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return float(dot / (sum(x * x for x in a) ** 0.5 * sum(y * y for y in b) ** 0.5))


def measure(
    embedder: Embedder,
    pairs: Sequence[tuple[str, str, bool]],
    threshold: float,
    guarded: bool = True,
) -> Result:
    """Count which pairs would share a cached answer."""
    hits = wrong = 0
    for first, second, same in pairs:
        matches = similarity(embedder, first, second) >= threshold
        if guarded:
            about = signature(first, SUPPLIERS)
            matches &= about is not None and about == signature(second, SUPPLIERS)
        hits += matches and same
        wrong += matches and not same
    possible = sum(same for _, _, same in pairs)
    return Result(hits, possible, wrong, len(pairs) - possible)


def main() -> None:
    """Print hits and wrong hits across thresholds."""
    embedder = LocalEmbedder(DatabaseSettings().model_dir)  # type: ignore[call-arg]
    for name, pairs in (("Calibration", CALIBRATION), ("Held out", HELD_OUT)):
        print(f"\n{name}\nThreshold  Guard  Hits   Wrong hits")
        for threshold in (0.75, 0.8, 0.85, 0.9, 0.95):
            for guarded in (False, True):
                r = measure(embedder, pairs, threshold, guarded)
                print(
                    f"{threshold:<10} {'yes' if guarded else 'no':<6} "
                    f"{r.hits}/{r.possible:<4} {r.wrong}/{r.traps}"
                )


if __name__ == "__main__":
    main()
