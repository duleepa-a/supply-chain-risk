"""The LangGraph workflow: plan, investigate in parallel, review, approve."""

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import Send, interrupt

from supply_risk.access.models import UserContext
from supply_risk.investigation.agents import SINGLE_AGENT, SPECIALISTS, run_agent
from supply_risk.investigation.critic import review_request
from supply_risk.investigation.decision import missing_checks
from supply_risk.investigation.models import Disruption, Mode
from supply_risk.investigation.orchestrator import (
    accept_tasks,
    plan_request,
    tasks_for_gaps,
)
from supply_risk.investigation.report import build_report
from supply_risk.investigation.state import State, TaskState
from supply_risk.investigation.tools import Toolbox
from supply_risk.llm.models import Tier
from supply_risk.llm.service import LanguageModel

MAX_ROUNDS = 4
MAX_MODEL_CALLS = 30

Workflow = CompiledStateGraph[State, UserContext, State, State]


class Nodes:
    """The steps of the workflow."""

    def __init__(
        self, model: LanguageModel, toolbox: Toolbox, critic_tier: Tier
    ) -> None:
        self._model = model
        self._toolbox = toolbox
        self._critic_tier = critic_tier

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

        A single agent gets the same code checks but no critic.
        """
        disruption = Disruption.model_validate(state["disruption"])
        gaps = missing_checks(disruption, state.get("facts", {}))
        if gaps or state["mode"] == Mode.SINGLE_AGENT:
            return {"gaps": gaps}
        request = review_request(disruption, state, self._critic_tier)
        verdict = self._model.ask(runtime.context.tenant_id, request)
        return {"gaps": [] if verdict.approved else verdict.gaps, "model_calls": 1}

    def after_review(self, state: State) -> str:
        """Go round again only if something is missing and limits allow."""
        within_limits = (
            state["round"] < MAX_ROUNDS
            and state.get("model_calls", 0) < MAX_MODEL_CALLS
        )
        return "orchestrate" if state["gaps"] and within_limits else "report"

    def report(self, state: State, runtime: Runtime[UserContext]) -> dict[str, Any]:
        """Build the report that waits for approval."""
        return {"report": build_report(state, runtime.context.role)}

    def approve(self, state: State) -> dict[str, Any]:
        """Pause until a person decides. Nothing costly may run before this."""
        decision = interrupt({"outcome": state["report"]["outcome"]})
        return {"report": state["report"] | {"decision": decision}}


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
