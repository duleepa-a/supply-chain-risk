"""Endpoint for searching documents."""

from typing import Annotated

from fastapi import APIRouter, Query

from supply_risk.api.dependencies import CurrentUser, Searches
from supply_risk.api.schemas import PassageResponse

router = APIRouter(tags=["search"])


@router.get("/search")
def search_documents(
    question: Annotated[str, Query(min_length=2, max_length=500)],
    user: CurrentUser,
    service: Searches,
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
) -> list[PassageResponse]:
    """Return permitted passages that match a question."""
    return [
        PassageResponse.from_passage(item)
        for item in service.search(user, question, limit)
    ]
