"""Usage figures for the dashboard. The database shows them to administrators."""

from typing import Any

from psycopg import Connection
from psycopg.rows import dict_row

from supply_risk.llm.pricing import cost_usd

_CALLS = """
    SELECT {group}, model,
        count(*) AS calls,
        count(*) FILTER (WHERE cached) AS replayed,
        coalesce(sum(input_tokens) FILTER (WHERE NOT cached), 0)::int AS input_tokens,
        coalesce(sum(output_tokens) FILTER (WHERE NOT cached), 0)::int
            AS output_tokens,
        percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms)
            FILTER (WHERE NOT cached) AS p50_ms,
        percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)
            FILTER (WHERE NOT cached) AS p95_ms,
        sum(waited_ms)::int AS waited_ms
    FROM llm_calls {where}
    GROUP BY {group}, model ORDER BY {group}, model
"""


def usage_report(conn: Connection) -> dict[str, Any]:
    """Return cost and latency by agent, by model and by request."""
    by_purpose = _priced(conn, _CALLS.format(group="purpose", where=""))
    by_request = _priced(
        conn,
        _CALLS.format(group="request_id", where="WHERE request_id <> ''"),
    )
    with conn.cursor(row_factory=dict_row) as cursor:
        answers = cursor.execute(
            "SELECT cache, count(*) AS requests, "
            "count(*) FILTER (WHERE escalated) AS escalated, "
            "percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50_ms, "
            "percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms "
            "FROM answer_requests GROUP BY cache ORDER BY cache"
        ).fetchall()
    counted = {row["cache"]: row["requests"] for row in answers}
    cacheable = counted.get("hit", 0) + counted.get("miss", 0)
    return {
        "total_cost_usd": sum(row["cost_usd"] for row in by_purpose),
        "cache_hit_rate": counted.get("hit", 0) / cacheable if cacheable else None,
        "answers": answers,
        "by_purpose": by_purpose,
        "by_request": by_request,
    }


def _priced(conn: Connection, query: str) -> list[dict[str, Any]]:
    """Run a usage query and add the list price of each row."""
    with conn.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(query.encode()).fetchall()
    for row in rows:
        row["cost_usd"] = cost_usd(
            row["model"], row["input_tokens"], row["output_tokens"]
        )
    return rows
