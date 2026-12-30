"""Runs one server over stdio, for clients such as Claude Desktop.

Usage: python -m supply_risk.mcp_servers operations|knowledge|world-events

The user comes from the login token in SUPPLY_RISK_TOKEN, checked on every
call, so an expired token stops working.
"""

import os
import sys
from pathlib import Path

from psycopg_pool import ConnectionPool

from supply_risk.access.models import UserContext
from supply_risk.access.tokens import read_token
from supply_risk.config import ApiSettings
from supply_risk.graph.connect import create_driver
from supply_risk.graph.service import GraphService
from supply_risk.graph.store import GraphStore
from supply_risk.knowledge.embeddings import LocalEmbedder
from supply_risk.knowledge.reranking import LocalReranker
from supply_risk.knowledge.search import SearchService
from supply_risk.mcp_servers.client import Server
from supply_risk.mcp_servers.factory import server_factory
from supply_risk.world.feeds import EventFeeds


def project_home() -> Path:
    """Return the folder that holds .env and the downloaded models."""
    default = Path(__file__).resolve().parents[3]
    return Path(os.environ.get("SUPPLY_RISK_HOME", default))


def main() -> None:
    """Start the server named on the command line."""
    if len(sys.argv) != 2 or sys.argv[1] not in set(Server):
        sys.exit(f"Name one server: {', '.join(Server)}")
    # Clients start this from their own folder.
    os.chdir(project_home())
    settings = ApiSettings()  # type: ignore[call-arg]

    def identity() -> UserContext:
        """Verify the token again for each call."""
        token = os.environ.get("SUPPLY_RISK_TOKEN", "")
        return read_token(token, settings.jwt_secret.get_secret_value())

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
        feeds = EventFeeds(cache_dir=Path(".event_cache"))
        factory = server_factory(pool, graph, search, feeds)
        factory(Server(sys.argv[1]), identity).run("stdio")


if __name__ == "__main__":
    main()
