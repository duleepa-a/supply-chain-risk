"""Shapes of a written answer."""

from enum import StrEnum

from pydantic import BaseModel, Field

from supply_risk.llm.models import Tier


class Reply(BaseModel):
    """What the model returns."""

    answered: bool = Field(description="False if the passages do not answer it")
    answer: str
    citations: list[str] = Field(description="IDs of the passages used")


class CacheStatus(StrEnum):
    """What the cache did with a question."""

    HIT = "hit"
    MISS = "miss"
    NOT_CACHEABLE = "not_cacheable"


class Answer(BaseModel):
    """What the person who asked receives."""

    answered: bool
    answer: str
    citations: list[str]
    cache: CacheStatus
    tier: Tier | None = None
    escalated: bool = False
