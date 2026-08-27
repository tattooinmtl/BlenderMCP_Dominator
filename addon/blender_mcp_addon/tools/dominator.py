"""BlenderMCP Dominator tools — asset generation and full-stack health checks."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

import bpy

from ..server import mcp, run_on_main


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def _addon_root() -> Path:
    """Return the directory containing the add-on __init__.py."""
    return Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Health check helpers
# ---------------------------------------------------------------------------

def _check_path(name: str, path: Path) -> dict[str, Any]:
    return {"name": name, "status": "ok" if path.exists() else "fail", "path": str(path)}


def _check_dominator_tree() -> dict[str, Any]:
    root = _addon_root() / "dominator"
    required = [
        "blender/lib/scene_setup.py",
        "blender/units/ranged_shooter.py",
        "client/package.json",
        "server/package.json",
        "shared/package.json",
    ]
    missing = [p for p in required if not (root / p).exists()]
    return {
        "name": "dominator_tree",
        "status": "ok" if not missing else "fail",
        "missing": missing,
        "root": str(root),
    }


def _get_mcp_endpoint() -> str:
    from ..server import get_server

    server = get_server()
    if server and server.endpoint:
        return server.endpoint
    addon = "blender_mcp_addon"
    prefs = bpy.context.preferences.addons.get(addon)
    if prefs:
        p = prefs.preferences
        return f"http://{p.host}:{p.port}/mcp"
    return "http://127.0.0.1:8765/mcp"


def _check_mcp_endpoint(endpoint: str) -> dict[str, Any]:
    try:
        req = urllib.request.Request(endpoint, method="GET")
        with urllib.request.urlopen(req, timeout=2) as resp:
            data = json.loads(resp.read().decode())
        return {"name": "mcp_endpoint", "status": "ok", "endpoint": endpoint, "response": data}
    except Exception as exc:  # noqa: BLE001
        return {"name": "mcp_endpoint", "status": "fail", "endpoint": endpoint, "error": str(exc)}


def _check_command(name: str, cmd: list[str]) -> dict[str, Any]:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
        if result.returncode == 0:
            return {"name": name, "status": "ok", "version": result.stdout.strip().splitlines()[0]}
        return {"name": name, "status": "unreachable", "error": result.stderr.strip() or result.stdout.strip()}
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "status": "unreachable", "error": str(exc)}


def _check_socket(name: str, host: str, port: int) -> dict[str, Any]:
    try:
        with socket.create_connection((host, port), timeout=2):
            return {"name": name, "status": "ok", "host": host, "port": port}
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "status": "unreachable", "error": str(exc)}


def _dominator_health_check_impl() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    root = _addon_root()
    checks.append(_check_path("addon_path", root / "__init__.py"))
    checks.append(_check_dominator_tree())
    endpoint = _get_mcp_endpoint()
    checks.append(_check_mcp_endpoint(endpoint))
    checks.append(_check_command("node", ["node", "--version"]))
    checks.append(_check_command("npm", ["npm", "--version"]))
    checks.append(_check_socket("mongodb", "127.0.0.1", 27017))
    checks.append(_check_socket("redis", "127.0.0.1", 6379))

    overall = "ok"
    for c in checks:
        if c["status"] == "fail":
            overall = "fail"
            break
        if c["status"] == "unreachable" and overall == "ok":
            overall = "degraded"

    return {"overall": overall, "checks": checks}


# ---------------------------------------------------------------------------
# Asset helpers
# ---------------------------------------------------------------------------

def _setup_scene_impl(resolution: int = 512, samples: int = 256, age: str = "medieval") -> dict[str, Any]:
    from ..dominator.blender.lib.scene_setup import setup_scene, setup_camera, setup_lighting, add_shadow_catcher
    from ..dominator.blender.lib.materials import init_materials

    setup_scene(resolution=resolution, samples=samples)
    setup_camera(ortho_scale=12.0, target_z=2.2, elevation=30, azimuth=45, distance=20)
    setup_lighting()
    add_shadow_catcher()
    materials = init_materials(age=age)
    return {
        "age": age,
        "resolution": resolution,
        "samples": samples,
        "materials": list(materials.keys()),
    }


def _build_unit_impl(unit: str, nation: str | None = None, age: str = "medieval") -> dict[str, Any]:
    from ..dominator.blender.lib.materials import init_materials
    from ..dominator.blender.lib.nation_palettes import apply_nation_palette

    materials = init_materials(age=age)
    if nation:
        apply_nation_palette(materials, nation)

    if unit == "ranged_shooter":
        from ..dominator.blender.units.ranged_shooter import build_ranged_shooter
        arm_obj, _walk, _shoot = build_ranged_shooter()
    else:
        raise ValueError(f"Unknown unit '{unit}'. Available: ranged_shooter.")

    return {"unit": unit, "age": age, "nation": nation, "armature": arm_obj.name}


def _list_units_impl() -> dict[str, Any]:
    return {"units": ["ranged_shooter"]}


def _build_building_impl(building: str, nation: str | None = None, age: str = "medieval") -> dict[str, Any]:
    from ..dominator.blender.lib.materials import init_materials
    from ..dominator.blender.lib.nation_palettes import apply_nation_palette

    materials = init_materials(age=age)
    if nation:
        apply_nation_palette(materials, nation)

    if building == "wall":
        from ..dominator.blender.buildings.wall import build_wall
        build_wall(materials, age=age)
    elif building == "town_center":
        from ..dominator.blender.buildings.town_center import build_town_center
        build_town_center(materials, age=age)
    else:
        raise ValueError(f"Unknown building '{building}'. Available: wall, town_center.")

    return {"building": building, "age": age, "nation": nation}


def _list_buildings_impl() -> dict[str, Any]:
    return {"buildings": ["wall", "town_center"]}


def _apply_nation_palette_impl(nation: str) -> dict[str, Any]:
    from ..dominator.blender.lib.materials import init_materials
    from ..dominator.blender.lib.nation_palettes import apply_nation_palette, NATION_PALETTES

    if nation not in NATION_PALETTES:
        raise ValueError(f"Unknown nation '{nation}'. Available: {', '.join(sorted(NATION_PALETTES))}.")

    materials = init_materials(age="medieval")
    apply_nation_palette(materials, nation)
    return {"nation": nation, "materials_updated": list(materials.keys())}


def _render_asset_impl(output_path: str) -> dict[str, Any]:
    scene = bpy.context.scene
    out_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"path": out_path, "format": scene.render.image_settings.file_format}


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="dominator_health_check",
    description="Full-stack health check: add-on path, bundle tree, MCP endpoint, Node/npm, MongoDB, Redis.",
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)
def dominator_health_check() -> dict[str, Any]:
    return run_on_main(_dominator_health_check_impl)


@mcp.tool(
    name="dominator_setup_scene",
    description="Set up a clean Dominator render scene: Cycles, camera, lighting, ground, materials.",
    input_schema={
        "type": "object",
        "properties": {
            "resolution": {"type": "integer", "default": 512, "description": "Render resolution in pixels (square)."},
            "samples": {"type": "integer", "default": 256, "description": "Cycles samples."},
            "age": {"type": "string", "default": "medieval", "description": "Age palette: stone, bronze, iron, classical, medieval, gunpowder, enlightenment, industrial, modern, digital."},
        },
        "additionalProperties": False,
    },
)
def dominator_setup_scene(resolution: int = 512, samples: int = 256, age: str = "medieval") -> dict[str, Any]:
    return run_on_main(_setup_scene_impl, resolution=resolution, samples=samples, age=age)


@mcp.tool(
    name="dominator_build_unit",
    description="Build a procedural DomiNations unit in the scene.",
    input_schema={
        "type": "object",
        "properties": {
            "unit": {"type": "string", "default": "ranged_shooter", "description": "Unit type."},
            "nation": {"type": "string", "description": "Optional nation palette override."},
            "age": {"type": "string", "default": "medieval", "description": "Age palette."},
        },
        "additionalProperties": False,
    },
)
def dominator_build_unit(unit: str = "ranged_shooter", nation: str | None = None, age: str = "medieval") -> dict[str, Any]:
    return run_on_main(_build_unit_impl, unit=unit, nation=nation, age=age)


@mcp.tool(
    name="dominator_list_units",
    description="List available procedural unit builders.",
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)
def dominator_list_units() -> dict[str, Any]:
    return run_on_main(_list_units_impl)


@mcp.tool(
    name="dominator_build_building",
    description="Build a procedural DomiNations building in the scene.",
    input_schema={
        "type": "object",
        "properties": {
            "building": {"type": "string", "default": "wall", "description": "Building type."},
            "nation": {"type": "string", "description": "Optional nation palette override."},
            "age": {"type": "string", "default": "medieval", "description": "Age palette."},
        },
        "additionalProperties": False,
    },
)
def dominator_build_building(building: str = "wall", nation: str | None = None, age: str = "medieval") -> dict[str, Any]:
    return run_on_main(_build_building_impl, building=building, nation=nation, age=age)


@mcp.tool(
    name="dominator_list_buildings",
    description="List available procedural building builders.",
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)
def dominator_list_buildings() -> dict[str, Any]:
    return run_on_main(_list_buildings_impl)


@mcp.tool(
    name="dominator_apply_nation_palette",
    description="Apply a nation palette to the current age materials.",
    input_schema={
        "type": "object",
        "properties": {
            "nation": {"type": "string", "description": "Nation name, e.g. romans, greeks, british."},
        },
        "required": ["nation"],
        "additionalProperties": False,
    },
)
def dominator_apply_nation_palette(nation: str) -> dict[str, Any]:
    return run_on_main(_apply_nation_palette_impl, nation=nation)


@mcp.tool(
    name="dominator_render_asset",
    description="Render the current scene to a PNG file.",
    input_schema={
        "type": "object",
        "properties": {
            "output_path": {"type": "string", "description": "Absolute path for the output PNG."},
        },
        "required": ["output_path"],
        "additionalProperties": False,
    },
)
def dominator_render_asset(output_path: str) -> dict[str, Any]:
    return run_on_main(_render_asset_impl, output_path=output_path)
