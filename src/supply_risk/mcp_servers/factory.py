"""Builds any of the three servers from shared services."""

from mcp.server.mcpserver import MCPServer
from psycopg_pool import ConnectionPool

from supply_risk.graph.service import GraphService
from supply_risk.knowledge.search import SearchService
from supply_risk.mcp_servers import knowledge, operations, world_events
from supply_risk.mcp_servers.client import Server, ServerFactory
from supply_risk.mcp_servers.models import Identity
from supply_risk.world.feeds import EventFeeds


def server_factory(
    pool: ConnectionPool,
    graph: GraphService,
    search: SearchService,
    feeds: EventFeeds,
) -> ServerFactory:
    """Return a function that builds a server by name."""

    def build(server: Server, identity: Identity) -> MCPServer:
        """Create one server."""
        match server:
            case Server.OPERATIONS:
                return operations.build_server(pool, identity)
            case Server.KNOWLEDGE:
                return knowledge.build_server(pool, graph, search, identity)
            case Server.WORLD_EVENTS:
                return world_events.build_server(feeds, identity)

    return build
