"""Compares the small model, the large model, routing and caching.

Each question is put to both models once. Routed and cached figures are
worked out from those measurements, so they cost no further requests.
Measurements are saved, and a run cut short by a quota resumes later.
"""

import json
import statistics
import time
from pathlib import Path
from typing import Any

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.answers.routing import choose_tier
from supply_risk.answers.writer import write_reply
from supply_risk.caching.signature import mentioned_names, signature
from supply_risk.config import GraphSettings
from supply_risk.evaluation.caching import SUPPLIERS, similarity
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.llm.factory import create_language_model
from supply_risk.llm.models import LlmError, Tier
from supply_risk.llm.pricing import cost_usd
from supply_risk.llm.service import LanguageModel

USER = UserContext("evaluation@orvane.example", "orvane", Role.OPERATIONS_MANAGER)
RESULTS = Path("build/answer_eval.json")

# (question, words the answer must contain, the same question reworded)
QUESTIONS = (
    ("What is Kestrel's lead time?", ["21"],
     "How long does Kestrel take to deliver?"),
    ("What is Lumora's lead time?", ["10"],
     "How many days does Lumora need to deliver?"),
    ("How does Halvorsen ship goods?", ["air freight"],
     "What shipping method does Halvorsen use?"),
    ("What is the unit price of KP-1?", ["142"], "How much does KP-1 cost?"),
    ("How many HP-1 units a day can Halvorsen supply?", ["400"],
     "What is Halvorsen's capacity per day for HP-1?"),
    ("Which firmware does HP-1 need?", ["2.3"],
     "What firmware version is required for HP-1?"),
    ("What is our policy on unapproved suppliers?", ["certificate", "contract"],
     "What is the rule for buying from unapproved suppliers?"),
    ("Compare the late-delivery penalties of Kestrel and Lumora.",
     ["4 percent", "3 percent"],
     "What is the difference between Kestrel and Lumora late-delivery penalties?"),
    ("Why might LP-1 be a risky backup for KP-1?", ["Eastcliff"],
     "Why is LP-1 a risk as a backup for KP-1?"),
    ("Do Aveline's email and formal notice disagree about the restart?",
     ["week", "three"],
     "Do the Aveline notices conflict on when they restart?"),
)  # fmt: skip


def measure(
    model: LanguageModel, search: SearchService, question: str, tier: Tier,
    expected: list[str],
) -> dict[str, Any]:  # fmt: skip
    """Ask one model and record quality, tokens and latency."""
    passages = search.search(USER, question, 6)
    try:
        reply, record = write_reply(model, USER.tenant_id, question, passages, tier)
    except LlmError as error:
        if "cite" not in str(error):
            raise
        return {"cited": False, "correct": False}
    text = reply.answer.casefold()
    return {
        "cited": reply.answered,
        "correct": all(word.casefold() in text for word in expected),
        "cost": cost_usd(record.model, record.input_tokens, record.output_tokens),
        "latency_ms": None if record.cached else record.latency_ms,
    }


def collect(model: LanguageModel, search: SearchService, saved: dict[str, Any]) -> None:
    """Measure whatever has not been measured yet."""
    for tier in Tier:
        for question, expected, _ in QUESTIONS:
            key = f"{tier}|{question}"
            if key in saved:
                continue
            try:
                saved[key] = measure(model, search, question, tier, expected)
            except LlmError as error:
                print(f"Skipped ({tier}): {question}: {error}")
                continue
            RESULTS.parent.mkdir(exist_ok=True)
            RESULTS.write_text(json.dumps(saved, indent=2), encoding="utf-8")


def routed_tier(question: str) -> Tier:
    """Return the model the router would choose."""
    names = {name.casefold().split()[0] for name in SUPPLIERS}
    return choose_tier(question, names & mentioned_names(question, SUPPLIERS))


def summarise(label: str, rows: list[dict[str, Any]]) -> str:
    """Return one line of quality, cost and latency."""
    costs = [row.get("cost", 0.0) for row in rows]
    times = sorted(row["latency_ms"] for row in rows if row.get("latency_ms"))
    p50 = f"{statistics.median(times):.0f}" if times else "n/a"
    slowest = times[-1] if times else "n/a"
    correct = sum(row["correct"] for row in rows)
    return (
        f"{label:<10} {correct}/{len(rows):<6} "
        f"${1000 * sum(costs) / len(rows):<9.3f} {p50:<8} {slowest}"
    )


def main() -> None:
    """Run the comparisons and print them."""
    settings = GraphSettings()  # type: ignore[call-arg]
    embedder = LocalEmbedder(settings.model_dir)
    saved = json.loads(RESULTS.read_text("utf-8")) if RESULTS.exists() else {}
    with ConnectionPool(settings.app_conninfo) as pool:
        search = SearchService(pool, embedder, LocalReranker(settings.model_dir))
        collect(create_language_model(settings, pool), search, saved)

    print(f"\n{'Setup':<10} {'Correct':<8} {'Per 1000':<10} {'p50 ms':<8} Slowest")
    setups = {
        "all small": [Tier.SMALL] * len(QUESTIONS),
        "all large": [Tier.LARGE] * len(QUESTIONS),
        "routed": [routed_tier(question) for question, _, _ in QUESTIONS],
    }
    for label, tiers in setups.items():
        keys = [f"{tier}|{q}" for tier, (q, _, _) in zip(tiers, QUESTIONS, strict=True)]
        rows = [saved[key] for key in keys if key in saved]
        if rows:
            missing = len(keys) - len(rows)
            note = f"  incomplete: {missing} not measured" if missing else ""
            print(summarise(label, rows) + note)

    hits = 0
    started = time.perf_counter()
    for question, _, reworded in QUESTIONS:
        about = signature(question, SUPPLIERS)
        close = similarity(embedder, question, reworded)
        hits += bool(
            about
            and about == signature(reworded, SUPPLIERS)
            and close >= settings.answer_cache_threshold
        )
    lookup = 1000 * (time.perf_counter() - started) / len(QUESTIONS)
    total = 2 * len(QUESTIONS)
    print(
        f"\nCache, each question asked twice in different words: {hits} of "
        f"{len(QUESTIONS)} repeats hit, so {hits}/{total} fewer model calls. "
        f"A lookup takes under {lookup:.0f} ms."
    )


if __name__ == "__main__":
    main()
