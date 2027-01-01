"""Scores extraction, then compares three ways to find dependent parts."""

from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from supply_risk.access.models import Label, Role, UserContext
from supply_risk.config import GraphSettings
from supply_risk.dataset.scenarios import (
    LATER_HIDDEN_LINKS,
    LATER_SUBSTITUTES,
    SHARED_SUB_SUPPLIER,
)
from supply_risk.graph.connect import create_driver
from supply_risk.graph.models import Path, Relation
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.factory import create_language_model
from supply_risk.llm.models import LlmRequest, Tier
from supply_risk.llm.service import LanguageModel

USER = UserContext("evaluation@orvane.example", "orvane", Role.OPERATIONS_MANAGER)

# (company, supplier parts that depend on it)
QUESTIONS: tuple[tuple[str, set[str]], ...] = (
    ("Eastcliff Substrates", {"KP-1", "LP-1"}),
    ("Brennwald Materials", {"HP-1"}),
    ("Kestrel Semiconductors", {"KP-1", "KE-2"}),
    ("Nordvik Chemicals", set()),
    ("Mirefield Plastics", {"KB-1"}),
    ("Tarn Polymers", {"OS-2"}),
    ("Marlow Optics", {"CM-5"}),
    ("Eastcliff Ceramics", set()),
)


class PartList(BaseModel):
    """Parts a model says are affected."""

    parts: list[str]


def score_links(store: GraphStore) -> None:
    """Compare the links in the graph with the answer key."""
    allowed = frozenset({Label.GENERAL, Label.PRICING, Label.CUSTOMER})
    expected = {
        "dependencies": {
            (link.sub_part, link.supplier_part_id)
            for link in SHARED_SUB_SUPPLIER.hidden_links + LATER_HIDDEN_LINKS
        },
        "substitutes": set(SHARED_SUB_SUPPLIER.approved_substitutes)
        | {(part, old) for part, old, _ in LATER_SUBSTITUTES},
    }
    relations = {
        "dependencies": Relation.INPUT_TO,
        "substitutes": Relation.CAN_REPLACE,
    }
    for name, relation in relations.items():
        found = {_ends(path) for path in store.links("orvane", relation, allowed)}
        right = len(found & expected[name])
        print(
            f"{name}: {right}/{len(expected[name])} found, {len(found) - right} wrong"
        )


def ask_vector_rag(
    search: SearchService, model: LanguageModel, company: str
) -> set[str]:
    """Let a model answer from the passages ordinary search returns."""
    question = f"Which of our supplier parts depend on {company}?"
    passages = search.search(USER, question, 6)
    context = "\n".join(f"- {p.title}: {p.content}" for p in passages)
    request = LlmRequest(
        purpose="evaluate_vector_rag",
        tier=Tier.SMALL,
        system="Answer with supplier part codes, using only the passages. "
        "Include a company's own parts. Return an empty list if none.",
        prompt=f"{context}\n\nQuestion: {question}",
        schema=PartList,
    )
    return set(model.ask(USER.tenant_id, request).parts)


def ask_sql(pool: ConnectionPool, company: str) -> set[str]:
    """Join business records only, which never mention sub-suppliers."""
    with pool.connection() as conn, conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', 'orvane', true), "
            "set_config('app.allowed_labels', 'general', true)"
        )
        rows = conn.execute(
            "SELECT p.id FROM supplier_parts AS p "
            "JOIN suppliers AS s ON s.id = p.supplier_id WHERE s.name = %s",
            [company],
        ).fetchall()
    return {row[0] for row in rows}


def main() -> None:
    """Print extraction scores and the comparison."""
    settings = GraphSettings()  # type: ignore[call-arg]
    with (
        ConnectionPool(settings.app_conninfo) as pool,
        create_driver(settings) as driver,
    ):
        store = GraphStore(driver, settings.graph_namespace)
        graph = GraphService(pool, store)
        search = SearchService(
            pool,
            LocalEmbedder(settings.model_dir),
            LocalReranker(settings.model_dir),
        )
        model = create_language_model(settings, pool)

        score_links(store)
        totals = {"sql": 0, "vector rag": 0, "graph": 0}
        print(f"\n{'Company':<24} {'SQL':<6} {'Vector RAG':<11} Graph")
        for company, expected in QUESTIONS:
            right = {
                "sql": ask_sql(pool, company) == expected,
                "vector rag": ask_vector_rag(search, model, company) == expected,
                "graph": set(graph.impact(USER, company).supplier_parts) == expected,
            }
            for name, correct in right.items():
                totals[name] += correct
            marks = ["yes" if value else "no" for value in right.values()]
            print(f"{company:<24} {marks[0]:<6} {marks[1]:<11} {marks[2]}")
        print(", ".join(f"{k}: {v}/{len(QUESTIONS)}" for k, v in totals.items()))


def _ends(path: Path) -> tuple[str, str]:
    """Return the names at both ends of a single link."""
    return path.nodes[0].name, path.nodes[-1].name


if __name__ == "__main__":
    main()
