"""The rules that decide the outcome. No model is involved."""

from typing import Any

from supply_risk.investigation.models import Disruption, Outcome

Facts = dict[str, Any]


def missing_checks(disruption: Disruption, facts: Facts) -> list[str]:
    """Return the checks that must happen before an outcome is trusted."""
    gaps = []
    if not facts.get("traced"):
        gaps.append(f"Trace the impact of {disruption.company}")
    if not facts.get("notices_read"):
        gaps.append(f"Read notices from {disruption.company}")
    if not facts.get("traced"):
        return gaps

    exposed = facts.get("exposed", {})
    stock = facts.get("stock", {})
    for component in sorted(set(exposed.values()) - set(stock)):
        gaps.append(f"Check stock cover of {component}")

    for component in short_components(disruption, facts):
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


def delays(disruption: Disruption, facts: Facts) -> list[int]:
    """Return every delay claimed by the user or a notice, shortest first."""
    stated = facts.get("notice_days", {}).values()
    return sorted({disruption.duration_days, *stated})


def short_components(
    disruption: Disruption, facts: Facts, days: int | None = None
) -> list[str]:
    """Return affected components that run out before supply returns.

    Without a number of days, the longest claimed delay is assumed.
    """
    delay = days or delays(disruption, facts)[-1]
    stock = facts.get("stock", {})
    return sorted(
        component
        for component in set(facts.get("exposed", {}).values())
        if component in stock and stock[component]["days_cover"] < delay
    )


def duration_cases(disruption: Disruption, facts: Facts) -> list[dict[str, Any]]:
    """Return the result for each claimed delay, if the claims differ."""
    claimed = delays(disruption, facts)
    if len(claimed) < 2:
        return []
    cases = []
    for days in claimed:
        outcome, parts = _decide_for(disruption, facts, days)
        sources = sorted(
            source
            for source, stated in facts.get("notice_days", {}).items()
            if stated == days
        )
        if days == disruption.duration_days:
            sources.insert(0, "entered by the user")
        cases.append(
            {
                "days": days,
                "outcome": outcome.value,
                "recommended_parts": parts,
                "sources": sources,
            }
        )
    return cases


def decide(disruption: Disruption, facts: Facts) -> tuple[Outcome, list[str]]:
    """Return the outcome and any recommended parts.

    If claimed delays lead to different results, a person has to choose.
    """
    if not facts.get("exposed") or missing_checks(disruption, facts):
        return Outcome.NEEDS_INFORMATION, []
    results = [
        _decide_for(disruption, facts, days) for days in delays(disruption, facts)
    ]
    if any(result != results[-1] for result in results):
        return Outcome.NEEDS_INFORMATION, []
    return results[-1]


def _decide_for(
    disruption: Disruption, facts: Facts, days: int
) -> tuple[Outcome, list[str]]:
    """Return the result if the delay lasts the given number of days."""
    short = short_components(disruption, facts, days)
    if not short:
        return Outcome.MONITOR, []

    usable = [p for p, reasons in assess_candidates(facts).items() if not reasons]
    covered = {facts["candidates"][part]["component"] for part in usable}
    if set(short) <= covered:
        return Outcome.ACT, usable
    return Outcome.NEEDS_INFORMATION, usable
