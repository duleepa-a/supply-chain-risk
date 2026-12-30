"""Endpoints for dependency questions."""

from typing import Annotated

from fastapi import APIRouter, Query

from supply_risk.api.dependencies import CurrentUser, Graphs
from supply_risk.graph.service import Impact

router = APIRouter(prefix="/graph", tags=["graph"])

Name = Annotated[str, Query(min_length=2, max_length=200)]


@router.get("/impact")
def read_impact(company: Name, user: CurrentUser, service: Graphs) -> Impact:
    """Return what depends on a company, with the evidence for each link."""
    return service.impact(user, company)


@router.get("/substitutes")
def read_substitutes(part: Name, user: CurrentUser, service: Graphs) -> list[str]:
    """Return parts approved to replace a part."""
    return service.substitutes(user, part)
