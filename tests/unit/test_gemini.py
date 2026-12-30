"""Tests for how Gemini failures are classified."""

from unittest.mock import Mock

import httpx2
import pytest
from pydantic import BaseModel

from supply_risk.llm.gemini import GeminiProvider
from supply_risk.llm.models import TemporaryLlmError


class Answer(BaseModel):
    """A minimal reply schema."""

    text: str


@pytest.mark.parametrize(
    "failure",
    [httpx2.ReadTimeout("slow"), httpx2.ConnectError("down"), ConnectionError()],
)
def test_network_failures_are_temporary(failure: Exception) -> None:
    """A timeout or dropped connection is retried, not fatal."""
    provider = GeminiProvider("not-a-real-key")
    provider._client = Mock()
    provider._client.models.generate_content.side_effect = failure

    with pytest.raises(TemporaryLlmError):
        provider.generate("model", "system", "prompt", Answer)
