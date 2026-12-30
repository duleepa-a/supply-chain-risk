"""Turns workflow updates into events a screen can show."""

from typing import Any


def progress_events(update: dict[str, Any]) -> list[dict[str, Any]]:
    """Describe what one workflow step did."""
    events = []
    if plan := update.get("orchestrate"):
        events.append({"type": "plan", "round": plan["round"], "tasks": plan["tasks"]})
    if work := update.get("specialist"):
        done = work["completed"][0]
        events.append(
            {
                "type": "agent",
                "agent": done["agent"],
                "question": done["question"],
                "calls": [item["call"] for item in work["evidence"]],
                "findings": [item["statement"] for item in work["findings"]],
            }
        )
    if review := update.get("review"):
        events.append(
            {
                "type": "review",
                "gaps": review["gaps"],
                "stalled": review.get("stalled", False),
            }
        )
    return events
