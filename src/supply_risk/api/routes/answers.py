"""Endpoints for asking questions and reading usage figures."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from supply_risk.access.models import Role
from supply_risk.answers.models import Answer
from supply_risk.api.dependencies import Answers, CurrentUser, Session, require_role
from supply_risk.database import metrics

router = APIRouter(tags=["answers"])


class Question(BaseModel):
    """A question about the company's documents."""

    question: str = Field(min_length=3, max_length=500)


@router.post("/ask")
def ask_question(body: Question, user: CurrentUser, service: Answers) -> Answer:
    """Answer from the documents you may read, with citations."""
    return service.ask(user, body.question)


@router.get("/metrics", dependencies=[Depends(require_role(Role.ADMINISTRATOR))])
def read_metrics(conn: Session) -> dict[str, Any]:
    """Return cost, latency and cache figures for your company."""
    return metrics.usage_report(conn)
