"""Fixed rules that mark sensitive text. A rule can only tighten a label."""

import re

from supply_risk.access.models import Label

_HEADING_RULES = (
    (Label.PRICING, re.compile(r"pric|penalt|discount|rebate|payment", re.I)),
    (Label.CUSTOMER, re.compile(r"customer (order|list|name)", re.I)),
)
_MONEY = re.compile(r"(\b(USD|EUR|GBP)|[$€£])\s?\d")


def rule_label(heading: str, body: str) -> Label | None:
    """Return the label the rules require, if any."""
    matches = {label for label, pattern in _HEADING_RULES if pattern.search(heading)}
    if _MONEY.search(body):
        matches.add(Label.PRICING)
    if not matches:
        return None
    return matches.pop() if len(matches) == 1 else Label.UNREVIEWED


def combine_labels(document: Label, rule: Label | None) -> Label:
    """Return a chunk's label, keeping it hidden if two restrictions clash."""
    if rule is None or document in (rule, Label.UNREVIEWED):
        return document
    if document is Label.GENERAL:
        return rule
    return Label.UNREVIEWED
