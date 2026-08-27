"""Tool registration.

With FastMCP, tools register themselves via the `@mcp.tool()` decorator
at import time -- the order in this file determines registration order.
No `register_all_tools()` call is needed anymore.
"""

from __future__ import annotations

# Importing each module executes its `@mcp.tool()` decorators, attaching
# the tool functions to the module-level `mcp` instance.
from . import (
    assets,
    code,
    dominator,
    info,
    materials,
    modifiers,
    objects,
    render,
    scene,
)

__all__ = (
    "assets",
    "code",
    "dominator",
    "info",
    "materials",
    "modifiers",
    "objects",
    "render",
    "scene",
)
