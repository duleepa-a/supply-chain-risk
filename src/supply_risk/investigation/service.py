"""Starts, reads and decides investigations for one user at a time."""

from collections.abc import Callable
from typing import Any
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.database import audit
from supply_risk.database.session import user_session
from supply_risk.investigation import repository
from supply_risk.investigation.models import Disruption, Mode
from supply_risk.investigation.progress import progress_events
from supply_risk.investigation.repository import Investigation, Summary
from supply_risk.investigation.workflow import Workflow
from supply_risk.llm.context import request_scope

Listener = Callable[[dict[str, Any]], None]


class NotAwaitingApprovalError(Exception):
    """Raised when an investigation cannot be decided."""


class InvestigationService:
    """Runs the workflow and records what happened."""

    def __init__(self, pool: ConnectionPool, workflow: Workflow) -> None:
        self._pool = pool
        self._workflow = workflow

    def start(
        self,
        user: UserContext,
        disruption: Disruption,
        mode: Mode = Mode.MULTI_AGENT,
        listener: Listener | None = None,
    ) -> Investigation:
        """Investigate until a person has to decide.

        The listener hears about each step as it finishes.
        """
        investigation_id = f"INV-{uuid4().hex[:12].upper()}"
        config = self._config(investigation_id)
        with request_scope(investigation_id):
            updates = self._workflow.stream(
                {"disruption": disruption.model_dump(mode="json"), "mode": mode.value},
                config,
                context=user,
                stream_mode="updates",
            )
            for update in updates:
                for event in progress_events(update):
                    if listener:
                        listener(event)
        report = self._workflow.get_state(config).values["report"]
        item = Investigation(investigation_id, "awaiting_approval", report)
        with user_session(self._pool, user) as conn:
            repository.save(conn, user, item)
            audit.record(conn, user, "investigate", {"investigation": item.id})
        return item

    def list_recent(self, user: UserContext) -> list[Summary]:
        """Return the user's newest investigations."""
        with user_session(self._pool, user) as conn:
            return repository.list_recent(conn)

    def read(self, user: UserContext, investigation_id: str) -> Investigation | None:
        """Return one of the user's investigations."""
        with user_session(self._pool, user) as conn:
            return repository.find(conn, investigation_id)

    def decide(
        self, user: UserContext, investigation_id: str, approved: bool, note: str
    ) -> Investigation:
        """Resume a paused investigation with the person's decision."""
        with user_session(self._pool, user) as conn:
            # Ownership is checked here, before any saved state is loaded.
            if not repository.claim(conn, investigation_id):
                raise NotAwaitingApprovalError("Nothing is waiting for your decision")

            decision = {"approved": approved, "note": note, "by": user.email}
            state = self._workflow.invoke(
                Command(resume=decision),
                self._config(investigation_id),
                context=user,
            )
            status = "approved" if approved else "rejected"
            item = Investigation(investigation_id, status, state["report"])
            repository.finish(conn, item)
            detail = {"investigation": item.id, "approved": approved}
            audit.record(conn, user, "decide", detail)
        return item

    def _config(self, investigation_id: str) -> RunnableConfig:
        """Return the settings that identify one saved workflow."""
        return {"configurable": {"thread_id": investigation_id}}
