"""Calls the tools of the three servers on behalf of one user."""

from collections.abc import Callable
from enum import StrEnum
from functools import partial
from typing import Any

import anyio
from mcp import Client
from mcp.server.mcpserver import MCPServer

from supply_risk.access.models import UserContext
from supply_risk.mcp_servers.models import Identity, ToolResult


class Server(StrEnum):
    """The three MCP servers."""

    OPERATIONS = "operations"
    KNOWLEDGE = "knowledge"
    WORLD_EVENTS = "world-events"


ServerFactory = Callable[[Server, Identity], MCPServer]


class ToolCallError(Exception):
    """Raised when a server cannot run a tool."""


class McpGateway:
    """Talks to the servers over MCP, inside this process.

    Each user gets their own server, so identity is fixed when it is built.
    Call it only from code that is not already running an event loop.
    """

    def __init__(self, factory: ServerFactory) -> None:
        self._factory = factory
        self._servers: dict[tuple[Server, UserContext], MCPServer] = {}

    def call(
        self, user: UserContext, server: Server, tool: str, arguments: dict[str, Any]
    ) -> ToolResult:
        """Run one tool and return its result."""
        key = (server, user)
        if key not in self._servers:
            self._servers[key] = self._factory(server, lambda: user)
        return anyio.run(partial(_call, self._servers[key], tool, arguments))


async def _call(server: MCPServer, tool: str, arguments: dict[str, Any]) -> ToolResult:
    """Send one request through the protocol."""
    async with Client(server) as client:
        result = await client.call_tool(tool, arguments)
    if result.is_error or result.structured_content is None:
        raise ToolCallError(f"{tool} failed")
    return ToolResult.model_validate(result.structured_content)
