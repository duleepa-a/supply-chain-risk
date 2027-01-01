"""Compares a single agent, the full workflow and the workflow without critic.

The cases and their expected results are fixed in dataset/cases.py.
"""

import json
import time
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.config import GraphSettings
from supply_risk.dataset.cases import CASES, Case
from supply_risk.graph.connect import create_driver
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.investigation.factory import create_investigations
from supply_risk.investigation.models import Disruption, Kind, Mode
from supply_risk.investigation.service import InvestigationService
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.factory import create_language_model
from supply_risk.llm.models import LlmError

USER = UserContext("evaluation@orvane.example", "orvane", Role.OPERATIONS_MANAGER)

REPORTS = Path("build/agent_reports.json")

# (name, mode, whether the critic runs)
SETUPS = (
    ("single agent", Mode.SINGLE_AGENT, False),
    ("multi-agent", Mode.MULTI_AGENT, True),
    ("no critic", Mode.MULTI_AGENT, False),
)


def run(service: InvestigationService, case: Case, mode: Mode) -> dict[str, Any]:
    """Investigate one case and score the result."""
    disruption = Disruption(
        kind=Kind(case.kind),
        company=case.disrupted,
        duration_days=case.days,
        as_of=case.as_of,
    )
    started = time.perf_counter()
    report = service.start(USER, disruption, mode).report
    right = report["outcome"] == case.outcome and sorted(
        report["recommended_parts"]
    ) == sorted(case.recommended)
    return {
        "case": case.title,
        "held_out": case.held_out,
        "correct": right,
        "calls": report["model_calls"],
        "rounds": report["rounds"],
        "seconds": round(time.perf_counter() - started),
        "report": report,
    }


def summarise(name: str, rows: list[dict[str, Any]]) -> str:
    """Return one line of totals for a setup."""
    held = [row for row in rows if row["held_out"]]
    return (
        f"{name:<13} {sum(r['correct'] for r in rows)}/{len(rows):<5} "
        f"{sum(r['correct'] for r in held)}/{len(held):<8} "
        f"{sum(r['calls'] for r in rows)}"
    )


def main() -> None:
    """Run every case in every setup and print what happened."""
    settings = GraphSettings()  # type: ignore[call-arg]
    with (
        ConnectionPool(settings.app_conninfo) as pool,
        create_driver(settings) as driver,
    ):
        graph = GraphService(pool, GraphStore(driver, settings.graph_namespace))
        search = SearchService(
            pool,
            LocalEmbedder(settings.model_dir),
            LocalReranker(settings.model_dir),
        )
        model = create_language_model(settings, pool)
        services = {
            name: create_investigations(
                pool, graph, search, model, InMemorySaver(), use_critic=critic
            )
            for name, _, critic in SETUPS
        }
        results: dict[str, list[dict[str, Any]]] = {name: [] for name, _, _ in SETUPS}
        print(f"{'Case':<30} {'Setup':<13} {'Correct':<8} Calls Rounds Outcome")
        for case in CASES:
            for name, mode, _ in SETUPS:
                try:
                    row = run(services[name], case, mode)
                except LlmError as error:
                    print(f"{case.title:<30} {name:<13} failed: {error}")
                    continue
                results[name].append(row)
                report = row["report"]
                print(
                    f"{case.title:<30} {name:<13} "
                    f"{'yes' if row['correct'] else 'NO':<8} {row['calls']:>5} "
                    f"{row['rounds']:>6} {report['outcome']} "
                    f"{report['recommended_parts']}"
                )
                REPORTS.parent.mkdir(exist_ok=True)
                REPORTS.write_text(
                    json.dumps(results, indent=2, default=str), encoding="utf-8"
                )
    print(f"\n{'Setup':<13} {'Correct':<7} {'Held out':<10} Model calls")
    for name, rows in results.items():
        print(summarise(name, rows))


if __name__ == "__main__":
    main()
