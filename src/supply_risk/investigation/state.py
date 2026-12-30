"""State shared by the workflow's nodes. Identity is deliberately not in it."""

from operator import add
from typing import Annotated, Any, TypedDict


def merge_facts(
    old: dict[str, dict[str, Any]], new: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Combine facts from agents that ran in parallel."""
    merged = dict(old)
    for group, values in new.items():
        merged[group] = {**merged.get(group, {}), **values}
    return merged


class State(TypedDict, total=False):
    """Everything saved between steps, as plain JSON values."""

    disruption: dict[str, Any]
    mode: str
    round: int
    tasks: list[dict[str, str]]
    completed: Annotated[list[dict[str, str]], add]
    facts: Annotated[dict[str, dict[str, Any]], merge_facts]
    evidence: Annotated[list[dict[str, str]], add]
    findings: Annotated[list[dict[str, Any]], add]
    model_calls: Annotated[int, add]
    gaps: list[str]
    report: dict[str, Any]


class TaskState(TypedDict):
    """What one specialist receives."""

    disruption: dict[str, Any]
    task: dict[str, str]
    task_id: str
