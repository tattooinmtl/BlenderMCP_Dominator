"""DEPRECATED -- moved to `server.mcp_server.run_on_main` in the v0.3.0
FastMCP rewrite. This module is kept only so any leftover references in
`sys.modules` from older sessions don't trigger a hard ImportError.
"""

from __future__ import annotations

# Re-export the new async `run_on_main` so anything that imported the old
# symbol still finds it.
from ..server.mcp_server import _MainThreadTimeoutError, run_on_main  # noqa: F401

__all__ = ("run_on_main", "_MainThreadTimeoutError")
