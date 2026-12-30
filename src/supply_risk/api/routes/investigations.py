"""Endpoints for running and deciding investigations."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from supply_risk.api.dependencies import CurrentUser, Investigations, Session
from supply_risk.database import audit, notes
from supply_risk.database.notes import Note
from supply_risk.investigation.models import Disruption, Mode
from supply_risk.investigation.repository import Investigation, Summary
from supply_risk.investigation.service import NotAwaitingApprovalError
from supply_risk.investigation.streaming import stream_investigation
from supply_risk.llm.models import LlmError

router = APIRouter(prefix="/investigations", tags=["investigations"])


class Decision(BaseModel):
    """A person's verdict on a report."""

    approved: bool
    note: str = Field(default="", max_length=1000)


@router.post("", status_code=status.HTTP_201_CREATED)
def start_investigation(
    disruption: Disruption,
    user: CurrentUser,
    service: Investigations,
    mode: Mode = Mode.MULTI_AGENT,
) -> Investigation:
    """Investigate a disruption. This can take a minute on the free tier."""
    try:
        return service.start(user, disruption, mode)
    except LlmError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.get("")
def list_investigations(user: CurrentUser, service: Investigations) -> list[Summary]:
    """Return your newest investigations."""
    return service.list_recent(user)


@router.post("/stream")
def stream_new_investigation(
    disruption: Disruption,
    user: CurrentUser,
    service: Investigations,
    mode: Mode = Mode.MULTI_AGENT,
) -> StreamingResponse:
    """Investigate and send one JSON line for each step as it happens."""
    lines = stream_investigation(service, user, disruption, mode)
    return StreamingResponse(lines, media_type="application/x-ndjson")


@router.get("/{investigation_id}")
def read_investigation(
    investigation_id: str, user: CurrentUser, service: Investigations
) -> Investigation:
    """Return one of your investigations."""
    item = service.read(user, investigation_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return item


@router.post("/{investigation_id}/decision")
def decide_investigation(
    investigation_id: str,
    decision: Decision,
    user: CurrentUser,
    service: Investigations,
) -> Investigation:
    """Approve or reject a waiting report."""
    try:
        return service.decide(user, investigation_id, decision.approved, decision.note)
    except NotAwaitingApprovalError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


class NoteDecision(BaseModel):
    """A person's verdict on a proposed note."""

    approved: bool


@router.get("/{investigation_id}/notes")
def read_notes(investigation_id: str, conn: Session) -> list[Note]:
    """Return the notes on one of your investigations."""
    return notes.list_for(conn, investigation_id)


@router.post(
    "/{investigation_id}/notes/{note_id}/decision",
    status_code=status.HTTP_204_NO_CONTENT,
)
def decide_note(
    investigation_id: str,
    note_id: int,
    decision: NoteDecision,
    user: CurrentUser,
    conn: Session,
) -> None:
    """Approve or reject a proposed note. No tool can do this."""
    if not notes.decide(conn, investigation_id, note_id, decision.approved):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No pending note")
    detail = {"note": note_id, "approved": decision.approved}
    audit.record(conn, user, "decide_note", detail)
