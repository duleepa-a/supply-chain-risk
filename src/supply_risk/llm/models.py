"""Request and response shapes, independent of any model provider."""

from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel


class Tier(StrEnum):
    """How demanding a task is."""

    SMALL = "small"
    LARGE = "large"


@dataclass(frozen=True, slots=True, kw_only=True)
class LlmRequest[T: BaseModel]:
    """One structured request."""

    purpose: str
    tier: Tier
    system: str
    prompt: str
    schema: type[T]


@dataclass(frozen=True, slots=True)
class ProviderReply:
    """Raw text and token counts from a provider."""

    text: str
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CallRecord:
    """What one request used."""

    purpose: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    waited_ms: int
    cached: bool


class LlmError(Exception):
    """Raised when no usable reply could be obtained."""


class TemporaryLlmError(LlmError):
    """A failure worth retrying, such as a rate limit or high demand."""
