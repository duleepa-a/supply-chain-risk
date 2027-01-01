"""Builds the final report from facts and supported findings."""

from typing import Any

from supply_risk.access.models import Label, Role
from supply_risk.access.policy import can_read
from supply_risk.investigation.decision import (
    assess_candidates,
    decide,
    duration_cases,
    freight_plan,
    missing_checks,
)
from supply_risk.investigation.models import Disruption
from supply_risk.investigation.state import State


def build_report(state: State, role: Role) -> dict[str, Any]:
    """Return the report shown to the person who asked."""
    disruption = Disruption.model_validate(state["disruption"])
    facts = state.get("facts", {})
    outcome, recommended = decide(disruption, facts)

    # Always stated by role, so it reveals nothing about hidden records.
    not_assessed = [
        "Supplier capacity and price, and free space on a route, are not verified."
    ]
    if not can_read(role, Label.CUSTOMER):
        not_assessed.append("Customer impact is not assessed for this role.")

    return {
        "disruption": disruption.model_dump(mode="json"),
        "outcome": outcome.value,
        "recommended_parts": recommended,
        "duration_cases": duration_cases(disruption, facts),
        "freight": freight_plan(facts, recommended),
        "rejected_parts": {
            part: reasons
            for part, reasons in assess_candidates(facts).items()
            if reasons
        },
        "affected_parts": facts.get("exposed", {}),
        "stock": facts.get("stock", {}),
        "orders_at_risk": facts.get("orders_at_risk", {}),
        "findings": state.get("findings", []),
        "open_questions": list(
            dict.fromkeys(missing_checks(disruption, facts) + state.get("gaps", []))
        ),
        "not_assessed": not_assessed,
        "evidence": sorted(state.get("evidence", []), key=lambda item: item["id"]),
        "trace": state.get("completed", []),
        "rounds": state.get("round", 0),
        "model_calls": state.get("model_calls", 0),
    }
