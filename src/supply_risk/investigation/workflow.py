"""The LangGraph workflow: plan, investigate in parallel, review, approve."""

from functools import partial
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import Send, interrupt

from supply_risk.access.models import UserContext
from supply_risk.investigation.agents import SINGLE_AGENT, SPECIALISTS, run_agent
from supply_risk.investigation.critic import accept_checks, review_request
from supply_risk.investigation.decision import missing_checks, short_components
from supply_risk.investigation.models import Disruption, Kind, Mode
from supply_risk.investigation.orchestrator import (
    accept_tasks,
    plan_request,
    tasks_for_gaps,
)
from supply_risk.investigation.report import build_report
from supply_risk.investigation.state import State, TaskState, knowledge_size
from supply_risk.investigation.tools import Toolbox
from supply_risk.llm.models import Tier
from supply_risk.llm.service import LanguageModel

MAX_ROUNDS = 4
MAX_MODEL_CALLS = 30

Workflow = CompiledStateGraph[State, UserContext, State, State]


class Nodes:
    """The steps of the workflow."""

    def __init__(
        self,
        model: LanguageModel,
        toolbox: Toolbox,
        critic_tier: Tier,
        use_critic: bool = False,
    ) -> None:
        self._model = model
        self._toolbox = toolbox
        self._critic_tier = critic_tier
        self._use_critic = use_critic

    def orchestrate(
        self, state: State, runtime: Runtime[UserContext]
    ) -> dict[str, Any]:
        """Choose the tasks for the next round."""
        disruption = Disruption.model_validate(state["disruption"])
        round_number = state.get("round", 0) + 1
        if state["mode"] == Mode.SINGLE_AGENT:
            gaps = state.get("gaps", [])
            missing = f". Still missing: {'; '.join(gaps)}" if gaps else ""
            question = f"Investigate{missing}"
            task = {"agent": SINGLE_AGENT.name, "question": question}
            return {"tasks": [task], "round": round_number}

        plan = self._model.ask(
            runtime.context.tenant_id, plan_request(disruption, state)
        )
        tasks = accept_tasks(plan, state.get("completed", []), set(SPECIALISTS))
        tasks = tasks or tasks_for_gaps(state.get("gaps", []))
        idle = idle_agents(disruption, state.get("facts", {}))
        tasks = [task for task in tasks if task.agent not in idle]
        return {
            "tasks": [task.model_dump() for task in tasks],
            "round": round_number,
            "model_calls": 1,
        }

    def dispatch(self, state: State) -> list[Send] | str:
        """Start one specialist per task, in parallel."""
        sends = [
            Send(
                "specialist",
                TaskState(
                    disruption=state["disruption"],
                    task=task,
                    task_id=f"{state['round']}-{number}",
                ),
            )
            for number, task in enumerate(state["tasks"], start=1)
        ]
        return sends or "review"

    def specialist(
        self, state: TaskState, runtime: Runtime[UserContext]
    ) -> dict[str, Any]:
        """Run one agent on one task."""
        name = state["task"]["agent"]
        spec = SINGLE_AGENT if name == SINGLE_AGENT.name else SPECIALISTS[name]
        return run_agent(
            spec,
            state["task"]["question"],
            state["task_id"],
            Disruption.model_validate(state["disruption"]),
            runtime.context,
            self._model,
            self._toolbox,
        )

    def review(self, state: State, runtime: Runtime[UserContext]) -> dict[str, Any]:
        """Check required facts in code, then ask the critic.

        A single agent gets the same code checks but no critic. A later round
        that found nothing new ends the investigation.
        """
        disruption = Disruption.model_validate(state["disruption"])
        facts = state.get("facts", {})
        gaps = missing_checks(disruption, facts)
        known = knowledge_size(state)
        if state["round"] > 1 and known <= state.get("known", 0):
            return {"gaps": gaps or state.get("gaps", []), "stalled": True}
        progress = {"known": known, "stalled": False}
        single = state["mode"] == Mode.SINGLE_AGENT
        if gaps or single or not self._use_critic:
            return progress | {"gaps": gaps}

        user = runtime.context
        tools = self._toolbox.describe()
        request = review_request(disruption, state, self._critic_tier, tools)
        verdict = self._model.ask(user.tenant_id, request)
        accepted = accept_checks(
            verdict,
            state,
            partial(self._toolbox.can_answer, user),
            bool(short_components(disruption, facts)),
        )
        gaps = [] if verdict.approved else accepted
        return progress | {"gaps": gaps, "model_calls": 1}

    def after_review(self, state: State) -> str:
        """Go round again only if something is missing and limits allow."""
        within_limits = (
            state["round"] < MAX_ROUNDS
            and state.get("model_calls", 0) < MAX_MODEL_CALLS
            and not state["stalled"]
        )
        return "orchestrate" if state["gaps"] and within_limits else "report"

    def report(self, state: State, runtime: Runtime[UserContext]) -> dict[str, Any]:
        """Build the report that waits for approval."""
        return {"report": build_report(state, runtime.context.role)}

    def approve(self, state: State) -> dict[str, Any]:
        """Pause until a person decides. Nothing costly may run before this."""
        decision = interrupt({"outcome": state["report"]["outcome"]})
        return {"report": state["report"] | {"decision": decision}}


def idle_agents(disruption: Disruption, facts: dict[str, Any]) -> set[str]:
    """Return the specialists with nothing useful to do yet.

    Nobody looks for replacements until code sees a shortage, and a closed
    port needs a new route, not a new supplier.
    """
    if disruption.kind is Kind.PORT:
        return {"sourcing"}
    short = short_components(disruption, facts)
    return set() if short else {"sourcing", "logistics"}


def build_workflow(nodes: Nodes, checkpointer: BaseCheckpointSaver[str]) -> Workflow:
    """Connect the nodes."""
    graph = StateGraph(State, context_schema=UserContext)
    graph.add_node("orchestrate", nodes.orchestrate)
    graph.add_node("specialist", nodes.specialist, input_schema=TaskState)
    graph.add_node("review", nodes.review)
    graph.add_node("report", nodes.report)
    graph.add_node("approve", nodes.approve)

    graph.add_edge(START, "orchestrate")
    graph.add_conditional_edges("orchestrate", nodes.dispatch, ["specialist", "review"])
    graph.add_edge("specialist", "review")
    graph.add_conditional_edges("review", nodes.after_review, ["orchestrate", "report"])
    graph.add_edge("report", "approve")
    graph.add_edge("approve", END)
    return graph.compile(checkpointer=checkpointer)
