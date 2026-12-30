"""Builds the language model from settings."""

from psycopg_pool import ConnectionPool

from supply_risk.config import GraphSettings
from supply_risk.database.usage import record_call
from supply_risk.llm.gemini import GeminiProvider
from supply_risk.llm.limiter import RateLimiter
from supply_risk.llm.models import Tier
from supply_risk.llm.quota import DailyQuota
from supply_risk.llm.replay import ReplayStore
from supply_risk.llm.service import LanguageModel


def create_language_model(
    settings: GraphSettings, pool: ConnectionPool
) -> LanguageModel:
    """Create the Gemini-backed model. Raise LlmError without a key."""
    return LanguageModel(
        provider=GeminiProvider(settings.gemini_api_key.get_secret_value()),
        models={Tier.SMALL: settings.small_model, Tier.LARGE: settings.large_model},
        limiters={
            Tier.SMALL: RateLimiter(settings.small_requests_per_minute),
            Tier.LARGE: RateLimiter(settings.large_requests_per_minute),
        },
        replay=ReplayStore(settings.llm_cache_dir),
        quota=DailyQuota(
            settings.llm_cache_dir / "usage.json",
            {
                settings.small_model: settings.small_requests_per_day,
                settings.large_model: settings.large_requests_per_day,
            },
        ),
        recorder=lambda tenant_id, record: record_call(pool, tenant_id, record),
    )
