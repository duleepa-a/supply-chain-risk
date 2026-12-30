"""Endpoint for reading the audit log."""

from fastapi import APIRouter, Depends

from supply_risk.access.models import Role
from supply_risk.api.dependencies import Session, require_role
from supply_risk.database import audit

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", dependencies=[Depends(require_role(Role.ADMINISTRATOR))])
def read_audit_log(session: Session) -> list[audit.AuditEntry]:
    """Return recent activity in the administrator's company."""
    return audit.list_entries(session)
