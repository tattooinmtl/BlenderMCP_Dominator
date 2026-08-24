"""MCP server package -- FastMCP-based."""

from __future__ import annotations

from .mcp_server import (
    SERVER_INSTRUCTIONS,
    SERVER_NAME,
    SERVER_VERSION,
    BlenderMCPServer,
    ServerState,
    _MainThreadTimeoutError,
    mcp,
    run_on_main,
)

__all__ = (
    "SERVER_NAME",
    "SERVER_VERSION",
    "SERVER_INSTRUCTIONS",
    "BlenderMCPServer",
    "ServerState",
    "_MainThreadTimeoutError",
    "mcp",
    "run_on_main",
)
