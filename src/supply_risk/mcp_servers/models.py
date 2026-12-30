"""What every tool returns, and how a server learns who is asking."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, Field

from supply_risk.access.models import UserContext

# Servers ask this for the user. It is never filled from tool arguments.
Identity = Callable[[], UserContext]


class ToolResult(BaseModel):
    """Text for a model and facts for code."""

    text: str
    facts: dict[str, Any] = Field(default_factory=dict)
