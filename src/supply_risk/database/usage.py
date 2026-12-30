"""Storage for language model usage."""

from dataclasses import asdict

from psycopg_pool import ConnectionPool

from supply_risk.database.session import indexing_session
from supply_risk.llm.context import current_request_id
from supply_risk.llm.models import CallRecord


def record_call(pool: ConnectionPool, tenant_id: str, record: CallRecord) -> None:
    """Save the usage of one request."""
    values = {
        "tenant_id": tenant_id,
        "request_id": current_request_id(),
        **asdict(record),
    }
    with indexing_session(pool, tenant_id) as conn:
        conn.execute(
            "INSERT INTO llm_calls (tenant_id, purpose, model, input_tokens, "
            "output_tokens, latency_ms, waited_ms, cached, request_id) VALUES ("
            "%(tenant_id)s, %(purpose)s, %(model)s, %(input_tokens)s, "
            "%(output_tokens)s, %(latency_ms)s, %(waited_ms)s, %(cached)s, "
            "%(request_id)s)",
            values,
        )
