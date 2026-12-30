"""Compares the multi-agent workflow with a single agent on known scenarios."""

import json
from datetime import date
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.config import GraphSettings
from supply_risk.graph.connect import create_driver
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.investigation.factory import create_investigations
from supply_risk.investigation.models import Disruption, Mode, Outcome
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.factory import create_language_model
from supply_risk.llm.models import LlmError

USER = UserContext("evaluation@orvane.example", "orvane", Role.OPERATIONS_MANAGER)

REPORTS = Path("build/agent_reports.json")

# (company, days, expected outcome, expected recommendation)
SCENARIOS: tuple[tuple[str, int, Outcome, list[str]], ...] = (
    ("Eastcliff Substrates", 21, Outcome.ACT, ["HP-1"]),
    ("Corvid Power Cells", 14, Outcome.MONITOR, []),
    ("Corvid Power Cells", 42, Outcome.NEEDS_INFORMATION, []),
    # Email says one week, formal notice says three.
    ("Aveline Displays", 7, Outcome.NEEDS_INFORMATION, []),
)


def main() -> None:
    """Run every scenario in both modes and print what happened."""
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
        service = create_investigations(
            pool,
            graph,
            search,
            create_language_model(settings, pool),
            InMemorySaver(),
        )
        reports = []
        print(f"{'Scenario':<28} {'Mode':<13} {'Correct':<8} Calls Rounds Outcome")
        for company, days, outcome, parts in SCENARIOS:
            disruption = Disruption(
                company=company, duration_days=days, as_of=date(2024, 4, 3)
            )
            for mode in Mode:
                name = f"{company[:22]}, {days}d"
                try:
                    report = service.start(USER, disruption, mode).report
                except LlmError as error:
                    print(f"{name:<28} {mode:<13} failed: {error}")
                    continue
                reports.append({"scenario": name, "mode": mode, "report": report})
                right = (
                    report["outcome"] == outcome
                    and report["recommended_parts"] == parts
                )
                print(
                    f"{name:<28} {mode:<13} {'yes' if right else 'no':<8} "
                    f"{report['model_calls']:>5} {report['rounds']:>6} "
                    f"{report['outcome']} {report['recommended_parts']}"
                )
    REPORTS.parent.mkdir(exist_ok=True)
    REPORTS.write_text(json.dumps(reports, indent=2, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
