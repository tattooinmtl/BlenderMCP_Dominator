"""`get_addon_info` -- the capability handshake every MCP client should call first."""

from __future__ import annotations

import sys
import bpy

from ..server import mcp, run_on_main

ADDON_NAME = "Blender MCP"
ADDON_VERSION = (0, 4, 0)
PROTOCOL_VERSION = "2024-11-05"
MIN_BLENDER = (4, 0, 0)


def _get_addon_info_impl() -> dict:
    return {
        "name": ADDON_NAME,
        "addon_version": list(ADDON_VERSION),
        "protocol_version": PROTOCOL_VERSION,
        "min_blender": list(MIN_BLENDER),
        "blender_version": list(bpy.app.version),
        "blender_version_string": bpy.app.version_string,
        "python_version": (
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        ),
        "transport": "streamable-http",
        "sdk": "blender_mcp.server",
    }


@mcp.tool(
    name="get_addon_info",
    description="Capability handshake: add-on name, version, protocol, Blender/Python version. Call this first when connecting to a fresh server.",
    input_schema={
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
)
def get_addon_info() -> dict:
    return run_on_main(_get_addon_info_impl)
