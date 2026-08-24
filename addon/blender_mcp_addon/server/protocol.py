"""Protocol module alias."""

from __future__ import annotations

from .mcp_server import PROTOCOL_VERSION, SERVER_INSTRUCTIONS, SERVER_NAME, SERVER_VERSION

__all__ = ("SERVER_NAME", "SERVER_VERSION", "PROTOCOL_VERSION", "SERVER_INSTRUCTIONS")
