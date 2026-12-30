"""The rules that decide the outcome. No model is involved."""

from typing import Any

from supply_risk.investigation.models import Disruption, Outcome

Facts = dict[str, Any]


def missing_checks(disruption: Disruption, facts: Facts) -> list[str]:
    """Return the checks that must happen before an outcome is trusted."""
    if not facts.get("traced"):
        return [f"Trace the impact of {disruption.company}"]
    gaps = []
    exposed = facts.get("exposed", {})
    stock = facts.get("stock", {})
    for component in sorted(set(exposed.values()) - set(stock)):
        gaps.append(f"Check stock cover of {component}")

    for component in _short_components(disruption, facts):
        parts = sorted(p for p, c in exposed.items() if c == component)
        for part in parts:
            found = facts.get("substitutes", {}).get(part)
            if found is None:
                gaps.append(f"Find approved substitutes for {part}")
                continue
            for candidate in found:
                if candidate not in facts.get("candidates", {}):
                    gaps.append(f"Check candidate {candidate}")
    return list(dict.fromkeys(gaps))


def assess_candidates(facts: Facts) -> dict[str, list[str]]:
    """Return why each candidate is rejected. An empty list means usable."""
    exposed = facts.get("exposed", {})
    results = {}
    for part, info in sorted(facts.get("candidates", {}).items()):
        reasons = []
        if part in exposed:
            reasons.append("depends on the disrupted company")
        if info["shared_with_replaced"]:
            shared = ", ".join(info["shared_with_replaced"])
            reasons.append(f"shares a sub-supplier with the part replaced: {shared}")
        if not info["qualified"]:
            reasons.append("no contract or certificate")
        if not set(info["replaces"]) & set(exposed):
            reasons.append("not approved to replace an affected part")
        results[part] = reasons
    return results


def decide(disruption: Disruption, facts: Facts) -> tuple[Outcome, list[str]]:
    """Return the outcome and any recommended parts."""
    if not facts.get("exposed") or missing_checks(disruption, facts):
        return Outcome.NEEDS_INFORMATION, []
    short = _short_components(disruption, facts)
    if not short:
        return Outcome.MONITOR, []

    usable = [p for p, reasons in assess_candidates(facts).items() if not reasons]
    covered = {facts["candidates"][part]["component"] for part in usable}
    if set(short) <= covered:
        return Outcome.ACT, usable
    return Outcome.NEEDS_INFORMATION, usable


def _short_components(disruption: Disruption, facts: Facts) -> list[str]:
    """Return affected components that run out before supply returns."""
    stock = facts.get("stock", {})
    return sorted(
        component
        for component in set(facts.get("exposed", {}).values())
        if component in stock
        and stock[component]["days_cover"] < disruption.duration_days
    )
