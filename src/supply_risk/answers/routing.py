"""Chooses the small or large model for a question. No model is involved."""

import re

from supply_risk.llm.models import Tier

_JUDGEMENT = re.compile(
    r"\b(why|compare|comparison|differ\w*|versus|vs|conflict\w*|disagree\w*|"
    r"risk\w*|both|each|all)\b"
)


def choose_tier(question: str, subjects: set[str]) -> Tier:
    """Send comparisons and multi-subject questions to the large model."""
    if _JUDGEMENT.search(question.casefold()) or len(subjects) > 1:
        return Tier.LARGE
    return Tier.SMALL
