"""The one way the application asks a language model for anything."""

import json
import time
from collections.abc import Callable
from typing import Protocol

from pydantic import BaseModel, ValidationError

from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import (
    CallRecord,
    LlmError,
    LlmRequest,
    ProviderReply,
    TemporaryLlmError,
    Tier,
)
from supply_risk.llm.quota import DailyQuota
from supply_risk.llm.replay import ReplayStore

RETRY_DELAYS = (5.0, 20.0, 60.0)

Recorder = Callable[[str, CallRecord], None]


class Provider(Protocol):
    """Anything that can answer a structured request."""

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Return one reply that follows the schema."""
        ...


class LanguageModel:
    """Adds saved replies, rate limits, retries and usage logging."""

    def __init__(
        self,
        provider: Provider,
        models: dict[Tier, str],
        limiters: dict[Tier, RateLimiter],
        replay: ReplayStore,
        recorder: Recorder,
        sleep: Callable[[float], None] = time.sleep,
        quota: DailyQuota | None = None,
    ) -> None:
        self._provider = provider
        self._models = models
        self._limiters = limiters
        self._replay = replay
        self._recorder = recorder
        self._sleep = sleep
        self._quota = quota

    def ask[T: BaseModel](self, tenant_id: str, request: LlmRequest[T]) -> T:
        """Return a validated reply, from disk when possible."""
        return self.ask_detailed(tenant_id, request)[0]

    def ask_detailed[T: BaseModel](
        self, tenant_id: str, request: LlmRequest[T]
    ) -> tuple[T, CallRecord]:
        """Return a validated reply and what it used."""
        model = self._models[request.tier]
        schema = json.dumps(request.schema.model_json_schema(), sort_keys=True)
        # The tenant is part of the key, so replies are never shared.
        key = self._replay.key(tenant_id, model, request.system, request.prompt, schema)

        reply = self._replay.load(key)
        cached = reply is not None
        waited = latency = 0.0
        if reply is None:
            reply, latency, waited = self._call(model, request)

        try:
            result = request.schema.model_validate_json(reply.text)
        except ValidationError as error:
            raise LlmError("The reply did not match the schema") from error

        if not cached:
            self._replay.save(key, reply)
        record = CallRecord(
            purpose=request.purpose,
            model=model,
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            latency_ms=round(latency * 1000),
            waited_ms=round(waited * 1000),
            cached=cached,
        )
        self._recorder(tenant_id, record)
        return result, record

    def _call[T: BaseModel](
        self, model: str, request: LlmRequest[T]
    ) -> tuple[ProviderReply, float, float]:
        """Call the provider, retrying temporary failures.

        Return the reply, its latency and the time spent waiting.
        """
        waited = 0.0
        for delay in (*RETRY_DELAYS, None):
            if self._quota:
                self._quota.take(model)
            waited += self._limiters[request.tier].wait()
            started = time.perf_counter()
            try:
                reply = self._provider.generate(
                    model, request.system, request.prompt, request.schema
                )
                return reply, time.perf_counter() - started, waited
            except TemporaryLlmError:
                if delay is None:
                    raise
                self._sleep(delay)
                waited += delay
        raise AssertionError("unreachable")
