"""Rebuilds all synthetic data: PDFs, database and answer key."""

import json
from dataclasses import asdict
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo

from supply_risk.config import BuildSettings
from supply_risk.database.checkpoints import recreate_checkpoints
from supply_risk.database.migrate import ensure_database, recreate_schema
from supply_risk.dataset.consistency import check_hidden_link, find_problems
from supply_risk.dataset.documents.pdf import render_pdf
from supply_risk.dataset.loader import load_tenant
from supply_risk.dataset.scenarios import LATER_HIDDEN_LINKS, SCENARIOS
from supply_risk.dataset.tenants.orvane import ORVANE
from supply_risk.dataset.tenants.tessmark import TESSMARK
from supply_risk.knowledge.embeddings import LocalEmbedder

TENANTS = {tenant.id: tenant for tenant in (ORVANE, TESSMARK)}


class InconsistentDataError(Exception):
    """Raised when the data does not match the answer key."""


def check_dataset() -> None:
    """Stop the build if any scenario disagrees with the data."""
    problems = [
        problem
        for scenario in SCENARIOS
        for problem in find_problems(TENANTS[scenario.tenant_id], scenario)
    ]
    for link in LATER_HIDDEN_LINKS:
        problems += check_hidden_link(ORVANE, link)
    if problems:
        raise InconsistentDataError("\n".join(problems))


def write_documents(folder: Path) -> int:
    """Render every document to PDF and return how many were written."""
    paths = [
        render_pdf(document, folder / tenant.id)
        for tenant in TENANTS.values()
        for document in tenant.documents
    ]
    return len(paths)


def write_answer_key(path: Path) -> None:
    """Save expected results and section labels for the evaluation."""
    section_labels = {
        document.id: {item.heading: item.label for item in document.sections}
        for tenant in TENANTS.values()
        for document in tenant.documents
    }
    content = {
        "scenarios": [asdict(scenario) for scenario in SCENARIOS],
        "section_labels": section_labels,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, default=str), encoding="utf-8")


def load_database(settings: BuildSettings) -> None:
    """Recreate the schema and load every tenant in one transaction.

    The PDFs must already be written.
    """
    embedder = LocalEmbedder(settings.model_dir)
    maintenance = make_conninfo(settings.admin_conninfo, dbname="postgres")
    with psycopg.connect(maintenance, autocommit=True) as conn:
        ensure_database(conn, settings.db_name)
    with psycopg.connect(settings.admin_conninfo) as conn:
        recreate_schema(conn, settings.db_app_password.get_secret_value())
        for tenant in TENANTS.values():
            load_tenant(
                conn,
                tenant,
                settings.demo_password.get_secret_value(),
                embedder,
                settings.build_dir / "documents" / tenant.id,
            )
    recreate_checkpoints(settings.admin_conninfo)


def main() -> None:
    """Run the full build."""
    settings = BuildSettings()  # type: ignore[call-arg]
    check_dataset()
    count = write_documents(settings.build_dir / "documents")
    write_answer_key(settings.build_dir / "answer_key" / "answers.json")
    load_database(settings)
    print(f"Built {len(TENANTS)} tenants, {count} documents.")


if __name__ == "__main__":
    main()
