"""Builds the knowledge graph. Run after build-data."""

from psycopg_pool import ConnectionPool

from supply_risk.config import GraphSettings
from supply_risk.graph.connect import create_driver
from supply_risk.graph.indexer import GraphIndexer
from supply_risk.graph.store import GraphStore
from supply_risk.llm.factory import create_language_model

TENANT_IDS = ("orvane", "tessmark")


def main() -> None:
    """Rebuild the graph of every demo tenant."""
    settings = GraphSettings()  # type: ignore[call-arg]
    with (
        ConnectionPool(settings.app_conninfo) as pool,
        create_driver(settings) as driver,
    ):
        store = GraphStore(driver, settings.graph_namespace)
        store.create_constraints()
        indexer = GraphIndexer(pool, store, create_language_model(settings, pool))
        for tenant_id in TENANT_IDS:
            print(f"{tenant_id}: {indexer.rebuild(tenant_id)} links from documents")


if __name__ == "__main__":
    main()
