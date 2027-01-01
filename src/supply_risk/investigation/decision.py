"""The rules that decide the outcome. No model is involved."""

from typing import Any

from supply_risk.investigation.models import Disruption, Kind, Outcome

Facts = dict[str, Any]


def missing_checks(disruption: Disruption, facts: Facts) -> list[str]:
    """Return the checks that must happen before an outcome is trusted."""
    gaps = []
    is_port = disruption.kind is Kind.PORT
    if not facts.get("traced"):
        first = "Find shipments through" if is_port else "Trace the impact of"
        gaps.append(f"{first} {disruption.company}")
    if not facts.get("notices_read"):
        gaps.append(f"Read notices from {disruption.company}")
    if not facts.get("traced"):
        return gaps

    exposed = facts.get("exposed", {})
    stock = facts.get("stock", {})
    for component in sorted(set(exposed.values()) - set(stock)):
        gaps.append(f"Check stock cover of {component}")

    short = short_components(disruption, facts)
    needed = (
        _held_shipments(facts, short)
        if is_port
        else _replacement_checks(facts, short, gaps)
    )
    for reference in needed:
        if reference not in facts.get("freight", {}):
            gaps.append(f"Check shipping options of {reference}")
    return list(dict.fromkeys(gaps))


def _replacement_checks(facts: Facts, short: list[str], gaps: list[str]) -> list[str]:
    """Add missing substitute checks and return the usable replacements."""
    exposed = facts.get("exposed", {})
    for component in short:
        for part in sorted(p for p, c in exposed.items() if c == component):
            found = facts.get("substitutes", {}).get(part)
            if found is None:
                gaps.append(f"Find approved substitutes for {part}")
                continue
            for candidate in found:
                if candidate not in facts.get("candidates", {}):
                    gaps.append(f"Check candidate {candidate}")
    return [
        part
        for part, reasons in assess_candidates(facts).items()
        if not reasons and facts["candidates"][part]["component"] in short
    ]


def _held_shipments(facts: Facts, components: list[str]) -> list[str]:
    """Return the held shipments carrying any of the components."""
    return sorted(
        shipment_id
        for shipment_id, item in facts.get("shipments", {}).items()
        if item["status"] == "held" and item["component_id"] in components
    )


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

    Without a number of days, the longest claimed delay is assumed. A held
    shipment still has to travel after its port reopens.
    """
    # A notice that work continues counts only if none states a delay.
    if facts.get("operating") and not facts.get("notice_days"):
        return []
    delay = days or delays(disruption, facts)[-1]
    stock = facts.get("stock", {})
    return sorted(
        component
        for component in set(facts.get("exposed", {}).values())
        if component in stock
        and stock[component]["days_cover"]
        < delay + _travel_days(disruption, facts, component)
    )


def _travel_days(disruption: Disruption, facts: Facts, component: str) -> int:
    """Return the days a held shipment needs once released."""
    if disruption.kind is not Kind.PORT:
        return 0
    return max(
        (
            facts["shipments"][shipment_id]["transit_days"]
            for shipment_id in _held_shipments(facts, [component])
        ),
        default=0,
    )


def freight_plan(facts: Facts, recommended: list[str]) -> list[dict[str, Any]]:
    """Return how each recommendation would travel and any gap in supply.

    A recommendation is a freight option ID or a replacement part code.
    """
    plan = []
    for reference, options in sorted(facts.get("freight", {}).items()):
        shipment = facts.get("shipments", {}).get(reference)
        candidate = facts.get("candidates", {}).get(reference)
        chosen = next((o for o in options if o["id"] in recommended), None)
        if chosen is None and reference in recommended and options:
            chosen = options[0]
        source = shipment or candidate
        if chosen is None or source is None:
            continue
        component = shipment["component_id"] if shipment else candidate["component"]
        cover = facts.get("stock", {}).get(component, {}).get("days_cover")
        gap = None if cover is None else max(0, chosen["transit_days"] - cover)
        plan.append(chosen | {"gap_days": gap})
    return plan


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

    if disruption.kind is Kind.PORT:
        return _decide_reroute(facts, short)

    usable = [p for p, reasons in assess_candidates(facts).items() if not reasons]
    covered = {facts["candidates"][part]["component"] for part in usable}
    if set(short) <= covered:
        return Outcome.ACT, usable
    return Outcome.NEEDS_INFORMATION, usable


def _decide_reroute(facts: Facts, short: list[str]) -> tuple[Outcome, list[str]]:
    """Choose the cheapest option that lands before stock runs out."""
    chosen: list[str] = []
    for shipment_id in _held_shipments(facts, short):
        component = facts["shipments"][shipment_id]["component_id"]
        cover = facts["stock"][component]["days_cover"]
        in_time = [
            option
            for option in facts.get("freight", {}).get(shipment_id, [])
            if option["transit_days"] <= cover
        ]
        if not in_time:
            return Outcome.NEEDS_INFORMATION, sorted(chosen)
        chosen.append(min(in_time, key=lambda option: option["cost_usd"])["id"])
    return Outcome.ACT, sorted(chosen)
