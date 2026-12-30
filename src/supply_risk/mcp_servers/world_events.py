"""MCP server for real earthquakes, storms and floods."""

from datetime import date

from mcp.server.mcpserver import MCPServer

from supply_risk.mcp_servers.models import Identity, ToolResult
from supply_risk.world.feeds import Event, EventFeeds, FeedError

_CAVEAT = "An event nearby does not show that a site stopped working."


def build_server(feeds: EventFeeds, identity: Identity) -> MCPServer:
    """Create the world events server."""
    server = MCPServer("world-events-mcp", log_level="WARNING")

    @server.tool()
    def events_near(
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        radius_km: float = 300,
    ) -> ToolResult:
        """Return disasters near a point between two dates, at most 31 days."""
        identity()
        try:
            found = feeds.near(latitude, longitude, start, end, radius_km)
        except (FeedError, ValueError) as error:
            return ToolResult(text=str(error))
        return _result(found)

    @server.tool()
    def events_in(place: str, start: date, end: date) -> ToolResult:
        """Return disasters naming a city or country, at most 31 days."""
        identity()
        try:
            found = feeds.in_place(place, start, end)
        except (FeedError, ValueError) as error:
            return ToolResult(text=str(error))
        return _result(found)

    return server


def _result(events: list[Event]) -> ToolResult:
    """List events with the reminder about what they prove."""
    if not events:
        return ToolResult(text="No events found")
    lines = [event.describe() for event in events]
    return ToolResult(
        text="\n".join([*lines, _CAVEAT]),
        facts={"events": {line: True for line in lines}},
    )
