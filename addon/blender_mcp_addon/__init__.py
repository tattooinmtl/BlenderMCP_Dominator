"""Blender MCP Add-on -- FastMCP-based bpy bridge for Blender 5.2 LTS.

Install:
    1. Run `pwsh ./scripts/setup_deps.ps1` once to install `fastmcp` into
       Blender's bundled Python 3.13.
    2. Zip the `blender_mcp_addon/` folder (e.g. `blender_mcp_addon.zip`).
    3. In Blender: Edit -> Preferences -> Add-ons -> Install... -> pick the
       zip.
    4. Enable the add-on.
    5. Open the add-on's preferences, set port (default 8765), click
       "Start Server".

Once running, the add-on serves an MCP endpoint at
    http://127.0.0.1:<port>/mcp
"""

from __future__ import annotations

import os
import sys
import traceback
from typing import TYPE_CHECKING

import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from bpy.types import AddonPreferences, Operator

from .server import SERVER_NAME, SERVER_VERSION, BlenderMCPServer, ServerState

if TYPE_CHECKING:
    pass

bl_info = {
    "name": "Blender MCP",
    "author": "Tattoo / MiniMax",
    "version": (0, 4, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Blender MCP",
    "description": "Expose bpy operations over MCP (JSON-RPC 2.0 / SSE / HTTP).",
    "category": "Interface",
}


# ---------------------------------------------------------------------------
# Site-packages bootstrap (Optional fallback)
# ---------------------------------------------------------------------------

def _bootstrap_user_site() -> None:
    try:
        import site  # noqa: PLC0415
    except ImportError:
        return
    user_site = site.getusersitepackages()
    if not user_site or not os.path.isdir(user_site):
        return
    if user_site not in sys.path:
        sys.path.insert(1, user_site)


_bootstrap_user_site()


# ---------------------------------------------------------------------------
# Server singleton
# ---------------------------------------------------------------------------

_server: BlenderMCPServer | None = None


def get_server() -> BlenderMCPServer:
    """Return the process-wide MCP server, creating it on first use."""
    global _server
    if _server is None:
        _server = BlenderMCPServer()
    return _server


def _resolve_prefs(context: bpy.types.Context):
    addon = __package__
    if addon in context.preferences.addons:
        return context.preferences.addons[addon].preferences
    return None


# ---------------------------------------------------------------------------
# Add-on preferences
# ---------------------------------------------------------------------------

_STATE_ICON = {
    "STOPPED": "PAUSE",
    "STARTING": "SORTTIME",
    "RUNNING": "CHECKMARK",
    "ERROR": "ERROR",
}


class BlenderMCPPreferences(AddonPreferences):
    bl_idname = __name__

    host: StringProperty(  # type: ignore[valid-type]
        name="Host",
        description="Interface to bind. 127.0.0.1 is recommended for safety.",
        default="127.0.0.1",
    )

    port: IntProperty(  # type: ignore[valid-type]
        name="Port",
        description="TCP port for the MCP Streamable HTTP server.",
        default=8765,
        min=1024,
        max=65535,
    )

    auth_token: StringProperty(  # type: ignore[valid-type]
        name="Auth Token",
        description=(
            "Optional shared secret. If set, clients must send "
            "`Authorization: Bearer <token>` on every request. "
            "Leave empty for loopback-only installs."
        ),
        default="",
        subtype="PASSWORD",
    )

    autostart: BoolProperty(  # type: ignore[valid-type]
        name="Auto-start on enable",
        description="Start the MCP server automatically when the add-on is enabled.",
        default=True,
    )

    def draw(self, context: bpy.types.Context) -> None:  # noqa: D401
        layout = self.layout
        col = layout.column(align=True)
        col.prop(self, "host")
        col.prop(self, "port")
        col.prop(self, "auth_token")
        col.prop(self, "autostart")
        col.separator()

        server = get_server()
        state_name = getattr(server.state, "name", str(server.state))
        col.label(text=f"State: {state_name}", icon=_STATE_ICON.get(state_name, "QUESTION"))
        if server.endpoint:
            col.label(text=server.endpoint)
        col.label(text=f"{SERVER_NAME} v{'.'.join(str(v) for v in bl_info['version'])}")
        col.separator()

        row = col.row(align=True)
        row.operator("blender_mcp.start_server", icon="PLAY")
        row.operator("blender_mcp.stop_server", icon="PAUSE")
        row.operator("blender_mcp.restart_server", icon="FILE_REFRESH")


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

class BLENDER_MCP_OT_start_server(Operator):
    """Start the MCP server with the current preferences."""

    bl_idname = "blender_mcp.start_server"
    bl_label = "Start MCP Server"

    def execute(self, context: bpy.types.Context) -> set[str]:  # noqa: D401
        prefs = _resolve_prefs(context)
        if prefs is None:
            self.report({"ERROR"}, "Blender MCP preferences not found.")
            return {"CANCELLED"}
        try:
            get_server().start(host=prefs.host, port=prefs.port, auth_token=prefs.auth_token)
        except Exception as exc:  # noqa: BLE001
            self.report({"ERROR"}, f"Failed to start: {exc}")
            traceback.print_exc()
            return {"CANCELLED"}
        self.report({"INFO"}, f"MCP server listening on {get_server().endpoint}")
        return {"FINISHED"}


class BLENDER_MCP_OT_stop_server(Operator):
    """Stop the MCP server."""

    bl_idname = "blender_mcp.stop_server"
    bl_label = "Stop MCP Server"

    def execute(self, context: bpy.types.Context) -> set[str]:  # noqa: D401
        get_server().stop()
        self.report({"INFO"}, "MCP server stopped.")
        return {"FINISHED"}


class BLENDER_MCP_OT_restart_server(Operator):
    """Restart the MCP server."""

    bl_idname = "blender_mcp.restart_server"
    bl_label = "Restart MCP Server"

    def execute(self, context: bpy.types.Context) -> set[str]:  # noqa: D401
        prefs = _resolve_prefs(context)
        get_server().stop()
        if prefs is None:
            self.report({"WARNING"}, "Preferences missing; server not restarted.")
            return {"CANCELLED"}
        try:
            get_server().start(host=prefs.host, port=prefs.port, auth_token=prefs.auth_token)
        except Exception as exc:  # noqa: BLE001
            self.report({"ERROR"}, f"Failed to restart: {exc}")
            return {"CANCELLED"}
        self.report({"INFO"}, "MCP server restarted.")
        return {"FINISHED"}


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------

class BLENDER_MCP_PT_panel(bpy.types.Panel):
    bl_label = "Blender MCP"
    bl_idname = "BLENDER_MCP_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blender MCP"

    def draw(self, context: bpy.types.Context) -> None:  # noqa: D401
        layout = self.layout
        server = get_server()
        state_name = getattr(server.state, "name", str(server.state))
        col = layout.column(align=True)
        col.label(text=f"State: {state_name}", icon=_STATE_ICON.get(state_name, "QUESTION"))
        if server.endpoint:
            col.label(text=server.endpoint)
        col.separator()
        col.operator("blender_mcp.start_server", icon="PLAY")
        col.operator("blender_mcp.stop_server", icon="PAUSE")


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

_classes = (
    BlenderMCPPreferences,
    BLENDER_MCP_OT_start_server,
    BLENDER_MCP_OT_stop_server,
    BLENDER_MCP_OT_restart_server,
    BLENDER_MCP_PT_panel,
)


def register() -> None:
    # Import the tool modules so the `@mcp.tool()` decorators fire and
    # register every tool with the module-level FastMCP instance.
    # Wrapped in a try/except so an import problem in a tool file is
    # logged but doesn't prevent the rest of the add-on from registering.
    try:
        from . import tools  # noqa: F401
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print(
            "[Blender MCP] Tool registration failed; the add-on is loaded "
            "but no MCP tools will be available. See the traceback above.",
            flush=True,
        )

    for cls in _classes:
        try:
            bpy.utils.register_class(cls)
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    # NO autostart on register. The user has to click Start in the
    # prefs panel. Autostart was causing Blender to crash in v0.3.0
    # when the user unchecked/rechecked the add-on while the previous
    # server was still bound to port 8765.
    addon = __package__
    if addon in bpy.context.preferences.addons:
        try:
            prefs = bpy.context.preferences.addons[addon].preferences
            prefs["autostart"] = False
        except Exception:  # noqa: BLE001
            pass


def unregister() -> None:
    if _server is not None:
        try:
            _server.stop()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    for cls in reversed(_classes):
        try:
            bpy.utils.unregister_class(cls)
        except Exception:  # noqa: BLE001
            # Class might already be unregistered if a prior unregister
            # call failed partway. Swallow the ValueError so the rest of
            # unregister completes cleanly.
            pass


__all__ = (
    "bl_info",
    "register",
    "unregister",
    "get_server",
    "BlenderMCPPreferences",
)
