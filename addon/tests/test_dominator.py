"""Tests for BlenderMCP Dominator tools (no Blender required)."""

from __future__ import annotations

import sys
import types
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "addon"))


def _install_bpy_stub() -> None:
    if "bpy" in sys.modules:
        return
    bpy = types.ModuleType("bpy")
    bpy.__path__ = []

    props = types.ModuleType("bpy.props")
    props.StringProperty = lambda **k: None
    props.IntProperty = lambda **k: None
    props.BoolProperty = lambda **k: None
    bpy.props = props
    sys.modules["bpy.props"] = props

    types_mod = types.ModuleType("bpy.types")
    types_mod.AddonPreferences = type("AddonPreferences", (), {"layout": None})
    types_mod.Operator = type("Operator", (), {})
    types_mod.Context = type("Context", (), {})
    types_mod.Panel = type("Panel", (), {})

    layout_mod = types.ModuleType("bpy.types.UILayout")
    layout_mod.column = lambda *a, **k: layout_mod
    layout_mod.row = lambda *a, **k: layout_mod
    layout_mod.label = lambda *a, **k: None
    layout_mod.prop = lambda *a, **k: None
    layout_mod.operator = lambda *a, **k: None
    layout_mod.separator = lambda *a, **k: None
    types_mod.UILayout = layout_mod
    sys.modules["bpy.types.UILayout"] = layout_mod

    bpy.types = types_mod
    sys.modules["bpy.types"] = types_mod

    utils = types.ModuleType("bpy.utils")
    utils.register_class = lambda cls: None
    utils.unregister_class = lambda cls: None
    bpy.utils = utils
    sys.modules["bpy.utils"] = utils

    timers = types.ModuleType("bpy.app.timers")
    timers.register = lambda *a, **k: None

    app = types.ModuleType("bpy.app")
    app.timers = timers
    app.version = (5, 2, 0)
    app.version_string = "5.2.0"
    bpy.app = app
    sys.modules["bpy.app"] = app
    sys.modules["bpy.app.timers"] = timers

    context = types.ModuleType("bpy.context")
    context.scene = types.SimpleNamespace()
    context.preferences = types.SimpleNamespace(addons={})
    context.view_layer = types.SimpleNamespace()
    bpy.context = context
    sys.modules["bpy.context"] = context

    ops = types.ModuleType("bpy.ops")
    bpy.ops = ops
    sys.modules["bpy.ops"] = ops

    data = types.ModuleType("bpy.data")
    bpy.data = data
    sys.modules["bpy.data"] = data

    sys.modules["bpy"] = bpy


_install_bpy_stub()

from blender_mcp_addon.server.mcp_server import registry  # noqa: E402
from blender_mcp_addon.tools import dominator  # noqa: E402


def test_dominator_tools_registered() -> None:
    names = {t["name"] for t in registry.list_tools()}
    expected = {
        "dominator_health_check",
        "dominator_setup_scene",
        "dominator_build_unit",
        "dominator_build_building",
        "dominator_render_asset",
        "dominator_list_units",
        "dominator_list_buildings",
        "dominator_apply_nation_palette",
    }
    assert expected.issubset(names), f"Missing: {expected - names}"


def test_list_units() -> None:
    result = dominator._list_units_impl()
    assert result["units"] == ["ranged_shooter"]


def test_list_buildings() -> None:
    result = dominator._list_buildings_impl()
    assert set(result["buildings"]) == {"wall", "town_center"}


def test_health_check_reports_addon_path() -> None:
    with patch("blender_mcp_addon.tools.dominator._get_mcp_endpoint") as mock_endpoint, \
         patch("blender_mcp_addon.tools.dominator._check_mcp_endpoint") as mock_mcp, \
         patch("blender_mcp_addon.tools.dominator._check_command") as mock_cmd, \
         patch("blender_mcp_addon.tools.dominator._check_socket") as mock_sock:
        mock_endpoint.return_value = "http://127.0.0.1:8765/mcp"
        mock_mcp.return_value = {"name": "mcp_endpoint", "status": "ok", "endpoint": "http://127.0.0.1:8765/mcp"}
        mock_cmd.return_value = {"name": "node", "status": "ok", "version": "v22.0.0"}
        mock_sock.return_value = {"name": "mongodb", "status": "unreachable", "error": "refused"}
        result = dominator._dominator_health_check_impl()

    assert result["overall"] in {"ok", "degraded"}
    names = {c["name"] for c in result["checks"]}
    assert "addon_path" in names
    assert "dominator_tree" in names
    assert "mcp_endpoint" in names
