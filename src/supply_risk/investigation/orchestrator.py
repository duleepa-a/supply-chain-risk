"""Chooses which specialists work next."""

from supply_risk.investigation.models import Disruption, Plan, Task
from supply_risk.investigation.state import State
from supply_risk.llm.models import LlmRequest, Tier

MAX_TASKS = 4

_SYSTEM = """You coordinate a supply chain investigation. Choose the next tasks,
at most four, for these specialists:
- impact: what is affected and how long stock lasts
- supplier_evidence: what notices and documents say about the disrupted company
- sourcing: replacement parts and whether they are usable
- logistics: shipments, shipping options and whether goods arrive in time
Tasks in one round run in parallel, so only give tasks that do not depend on
each other. Do not send sourcing before a shortage is known.
If a port is disrupted, send logistics at once and never sourcing. Name the exact
company, part or component in each question."""


def plan_request(disruption: Disruption, state: State) -> LlmRequest[Plan]:
    """Build the prompt for the next round of tasks."""
    done = "\n".join(
        f"- {item['agent']}: {item['question']}" for item in state.get("completed", [])
    )
    findings = "\n".join(f"- {f['statement']}" for f in state.get("findings", []))
    gaps = "\n".join(f"- {gap}" for gap in state.get("gaps", []))
    return LlmRequest(
        purpose="orchestrator",
        tier=Tier.SMALL,
        system=_SYSTEM,
        prompt=(
            f"Disrupted {disruption.kind}: {disruption.company}\n"
            f"Expected duration: {disruption.duration_days} days\n"
            f"Report: {disruption.description or 'none'}\n\n"
            f"Tasks already done:\n{done or 'none'}\n\n"
            f"Findings:\n{findings or 'none'}\n\n"
            f"Still missing:\n{gaps or 'not yet checked'}"
        ),
        schema=Plan,
    )


def accept_tasks(
    plan: Plan, completed: list[dict[str, str]], known: set[str]
) -> list[Task]:
    """Drop unknown agents and repeated tasks, and cap the number."""
    seen = {(item["agent"], item["question"].casefold()) for item in completed}
    accepted = []
    for task in plan.tasks:
        key = (task.agent, task.question.casefold())
        if task.agent in known and key not in seen:
            seen.add(key)
            accepted.append(task)
    return accepted[:MAX_TASKS]


def tasks_for_gaps(gaps: list[str]) -> list[Task]:
    """Assign missing checks directly if the model proposed nothing new."""
    owners = {
        "sourcing": (
            "Find approved",
            "Check candidate",
            "find_substitutes",
            "check_candidate",
        ),
        "supplier_evidence": ("Read notices", "read_notices", "search_documents"),
        "logistics": (
            "Find shipments",
            "Check shipping options",
            "find_shipments",
            "shipping_options",
        ),
    }
    tasks = []
    for gap in gaps[:MAX_TASKS]:
        agent = next(
            (name for name, starts in owners.items() if gap.startswith(starts)),
            "impact",
        )
        tasks.append(Task(agent=agent, question=gap, reason="required check"))
    return tasks
