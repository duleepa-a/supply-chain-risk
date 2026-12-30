"""Tests for saved replies, retries and rate limits."""

from pathlib import Path

import pytest
from pydantic import BaseModel

from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import (
    CallRecord,
    LlmError,
    LlmRequest,
    ProviderReply,
    TemporaryLlmError,
    Tier,
)
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel


class Answer(BaseModel):
    """A tiny reply schema."""

    value: str


class ScriptedProvider:
    """Plays back a list of replies and errors."""

    def __init__(self, *steps: str | Exception) -> None:
        self.steps = list(steps)
        self.calls = 0

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Return or raise the next step."""
        self.calls += 1
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return ProviderReply(step, 5, 7)


REQUEST = LlmRequest(
    purpose="test", tier=Tier.SMALL, system="s", prompt="p", schema=Answer
)
GOOD = '{"value": "ok"}'


def make_model(
    provider: ScriptedProvider, folder: Path, records: list[CallRecord]
) -> LanguageModel:
    """Build a model that never sleeps."""
    return LanguageModel(
        provider=provider,
        models={Tier.SMALL: "small", Tier.LARGE: "large"},
        limiters={tier: RateLimiter(6000, sleep=lambda _: None) for tier in Tier},
        replay=ReplayStore(folder),
        recorder=lambda _, record: records.append(record),
        sleep=lambda _: None,
    )


def test_repeat_requests_use_no_quota(tmp_path: Path) -> None:
    """The second identical request is served from disk."""
    provider, records = ScriptedProvider(GOOD), []
    model = make_model(provider, tmp_path, records)
    assert model.ask("a", REQUEST) == model.ask("a", REQUEST)
    assert provider.calls == 1
    assert [record.cached for record in records] == [False, True]


def test_saved_replies_are_not_shared_between_tenants(tmp_path: Path) -> None:
    """Another tenant's identical request calls the model again."""
    provider = ScriptedProvider(GOOD, GOOD)
    model = make_model(provider, tmp_path, [])
    model.ask("a", REQUEST)
    model.ask("b", REQUEST)
    assert provider.calls == 2


def test_temporary_failures_are_retried(tmp_path: Path) -> None:
    """A busy model is tried again."""
    provider = ScriptedProvider(TemporaryLlmError("busy"), GOOD)
    assert make_model(provider, tmp_path, []).ask("a", REQUEST).value == "ok"


def test_retries_are_limited(tmp_path: Path) -> None:
    """After three failures the error reaches the caller."""
    provider = ScriptedProvider(*[TemporaryLlmError("busy")] * 3)
    with pytest.raises(TemporaryLlmError):
        make_model(provider, tmp_path, []).ask("a", REQUEST)
    assert provider.calls == 3


def test_bad_reply_is_not_saved(tmp_path: Path) -> None:
    """A reply that breaks the schema raises and is asked again next time."""
    provider = ScriptedProvider('{"wrong": 1}', GOOD)
    model = make_model(provider, tmp_path, [])
    with pytest.raises(LlmError):
        model.ask("a", REQUEST)
    assert model.ask("a", REQUEST).value == "ok"


def test_rate_limiter_spaces_requests() -> None:
    """Requests are spread evenly over a minute."""
    waits: list[float] = []
    limiter = RateLimiter(10, clock=lambda: 100.0, sleep=waits.append)
    assert [limiter.wait() for _ in range(3)] == [0.0, 6.0, 12.0]
    assert waits == [6.0, 12.0]
