"""Compares the search modes on questions with known answers."""

from psycopg_pool import ConnectionPool

from supply_risk.access.models import Role, UserContext
from supply_risk.config import BuildSettings
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchMode, SearchService

# (question, document that answers it, section)
QUESTIONS = (
    ("How long does Kestrel take to ship an order?", "ORV-CON-001", "1. Delivery"),
    ("How much do we pay for a KP-1?", "ORV-CON-001", "3. Unit"),
    ("What happens if Lumora is late?", "ORV-CON-002", "4. Late"),
    ("How are Halvorsen's goods transported?", "ORV-CON-003", "2. Shipping"),
    ("Who makes the board material inside KP-1?", "ORV-AUD-001", "Materials"),
    ("What is ES-40?", "ORV-AUD-001", "Materials"),
    ("How many processors can Lumora deliver per day?", "ORV-AUD-002", "Capacity"),
    ("Is there a second source for Lumora's panel?", "ORV-AUD-002", "Incoming"),
    ("Where does Halvorsen get its substrate?", "ORV-AUD-003", "Incoming"),
    ("Has the German processor been certified?", "ORV-CER-003", "Result"),
    ("Which chips can we swap in for Kestrel's?", "ORV-ENG-014", "Approved"),
    ("Can we buy from a vendor we never vetted?", "ORV-POL-003", "Unapproved"),
    ("What must a backup vendor not have in common?", "ORV-POL-003", "Shared"),
    ("Why did the Taiwanese factory halt?", "ORV-NOT-021", "Production"),
    # Part numbers, similar names, old versions and look-alike documents.
    ("What is Kestrel's current delivery time?", "ORV-CON-001", "1. Delivery"),
    ("What is the price of CM-5?", "ORV-CON-004", "3. Unit"),
    ("Lead time for SP-3", "ORV-CON-005", "1. Delivery"),
    ("Lead time for CH-2", "ORV-CON-006", "1. Delivery"),
    ("When does KB-1 ship after ordering?", "ORV-CON-007", "1. Delivery"),
    ("How is OS-2 shipped?", "ORV-CON-008", "2. Shipping"),
    ("What does HG-4 cost?", "ORV-CON-009", "3. Unit"),
    ("Penalty if Quillon delivers late", "ORV-CON-010", "4. Late"),
    ("What is SW-3?", "ORV-AUD-006", "Incoming"),
    ("What is SW-9?", "ORV-AUD-007", "Incoming"),
    ("Is the CJ-8 certificate still valid?", "ORV-CER-008", "Result"),
    ("Which part can stand in for KB-1?", "ORV-ENG-021", "Approved"),
    ("Is the Kaohsiung port open?", "ORV-NOT-031", "Notice"),
    ("When will Busan load ships again?", "ORV-NOT-032", "Notice"),
    ("Why are the Hamburg terminals shut?", "ORV-NOT-033", "Notice"),
    ("What happened at Ferrant?", "ORV-NOT-041", "Notice"),
    ("Is the Hsinchu connector plant still running?", "ORV-NOT-043", "Notice"),
    ("How many camera modules can Marlow build a day?", "ORV-AUD-004", "Capacity"),
)


def measure(service: SearchService, mode: SearchMode) -> tuple[int, int]:
    """Count questions answered in the first result and in the first three."""
    user = UserContext("evaluation@orvane.example", "orvane", Role.OPERATIONS_MANAGER)
    top_one = top_three = 0
    for question, document_id, section in QUESTIONS:
        results = service.search(user, question, 3, mode)
        hits = [
            item.document_id == document_id and item.section.startswith(section)
            for item in results
        ]
        top_one += any(hits[:1])
        top_three += any(hits)
    return top_one, top_three


def main() -> None:
    """Print a comparison table."""
    settings = BuildSettings()  # type: ignore[call-arg]
    with ConnectionPool(settings.app_conninfo) as pool:
        service = SearchService(
            pool,
            LocalEmbedder(settings.model_dir),
            LocalReranker(settings.model_dir),
        )
        total = len(QUESTIONS)
        print(f"{'Mode':<10} {'Top 1':>7} {'Top 3':>7}")
        for mode in SearchMode:
            first, three = measure(service, mode)
            print(f"{mode:<10} {first:>4}/{total} {three:>4}/{total}")


if __name__ == "__main__":
    main()
