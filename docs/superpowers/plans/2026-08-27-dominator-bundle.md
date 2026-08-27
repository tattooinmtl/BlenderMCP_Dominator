# BlenderMCP Dominator Bundle — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fuse the full DomiNations/OpenCivilizations project into the Blender MCP add-on as a nested bundle, expose DomiNations procedural asset generation and full-stack health checks as MCP tools, add a `/dominator` Claude skill/command, update packaging/docs/tests, and push the result to `https://github.com/tattooinmtl/BlenderMCP_Dominator.git`.

**Architecture:** The DomiNations tree lives under `addon/blender_mcp_addon/dominator/`. A new `tools/dominator.py` registers MCP tools that import the existing procedural builders (`units/ranged_shooter.py`, `buildings/wall.py`, `buildings/town_center.py`, `lib/scene_setup.py`, etc.) and run them on Blender's main thread. A root `.claude/` skill/command provides agent instructions without depending on the nested `dominations-master/.claude` files. The installer script prunes Node/build artifacts from the add-on zip.

**Tech Stack:** Python 3.11+, Blender 5.2 LTS bundled Python, `bpy`, stdlib `http.server` MCP bridge, pytest, ruff, PowerShell.

## Global Constraints

- Add-on must remain installable as a single `.zip` from `build/blender_mcp_addon.zip`.
- No third-party Python packages may be required inside Blender (stdlib only).
- All `bpy`-touching tool handlers must use `run_on_main(...)` from `blender_mcp_addon.server`.
- Tool names must be prefixed with `dominator_` to avoid collisions.
- The bundled `dominator/` tree must keep its original `client/`, `server/`, `shared/`, `blender/`, `docs/`, and `public/` contents.
- `node_modules/`, `dist/`, `build/`, `.git/`, `.env*`, and `__pycache__` must be excluded from the zip/install copy.
- Health check treats MongoDB/Redis as optional: unreachable = `degraded`, not a hard failure.
- Repository will be pushed to `https://github.com/tattooinmtl/BlenderMCP_Dominator.git` after tests pass.

---

## Task 1: Relocate `dominations-master` into the add-on

**Files:**
- Create: `addon/blender_mcp_addon/dominator/__init__.py`
- Move: `dominations-master/` → `addon/blender_mcp_addon/dominator/`
- Delete: top-level `dominations-master/` after move

**Interfaces:**
- Consumes: existing `dominations-master/` tree.
- Produces: `addon/blender_mcp_addon/dominator/` containing the full DomiNations project.

- [ ] **Step 1: Move the directory**

```bash
mv dominations-master addon/blender_mcp_addon/dominator
```

- [ ] **Step 2: Add a package marker**

Create `addon/blender_mcp_addon/dominator/__init__.py`:

```python
"""BlenderMCP Dominator — bundled DomiNations/OpenCivilizations assets and code."""
```

- [ ] **Step 3: Verify the tree is present**

```bash
ls addon/blender_mcp_addon/dominator/blender/units
ls addon/blender_mcp_addon/dominator/client
ls addon/blender_mcp_addon/dominator/server
```

Expected: `ranged_shooter.py`, `package.json`, `package.json` respectively.

- [ ] **Step 4: Commit**

```bash
git add addon/blender_mcp_addon/dominator
git commit -m "chore: bundle dominations-master under addon/blender_mcp_addon/dominator"
```

---

## Task 2: Create the Dominator MCP tool module

**Files:**
- Create: `addon/blender_mcp_addon/tools/dominator.py`

**Interfaces:**
- Consumes: `mcp` registry and `run_on_main` from `..server`; builders from `..dominator.blender.*`.
- Produces: tools `dominator_health_check`, `dominator_setup_scene`, `dominator_build_unit`, `dominator_build_building`, `dominator_render_asset`, `dominator_list_units`, `dominator_apply_nation_palette`.

- [ ] **Step 1: Write the tool module skeleton**

Create `addon/blender_mcp_addon/tools/dominator.py`:

```python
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
```

- [ ] **Step 2: Syntax-check the new module**

```bash
python -m py_compile addon/blender_mcp_addon/tools/dominator.py
```

Expected: no output (success).

- [ ] **Step 3: Commit**

```bash
git add addon/blender_mcp_addon/tools/dominator.py
git commit -m "feat: add dominator MCP tools for health check and asset generation"
```

---

## Task 3: Wire the new tools into the tool registry

**Files:**
- Modify: `addon/blender_mcp_addon/tools/__init__.py`

**Interfaces:**
- Consumes: `dominator` module with `@mcp.tool` decorators.
- Produces: `dominator_*` tools appear in `tools/list` responses.

- [ ] **Step 1: Add the import**

Edit `addon/blender_mcp_addon/tools/__init__.py`. Add `dominator` to the import tuple:

```python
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
```

Also add `"dominator"` to `__all__`.

- [ ] **Step 2: Run the registration test**

```bash
pytest addon/tests/test_protocol.py::test_tools_registered_count -v
```

Expected: PASS; tool count increases by 7.

- [ ] **Step 3: Commit**

```bash
git add addon/blender_mcp_addon/tools/__init__.py
git commit -m "chore: register dominator tools in tool registry"
```

---

## Task 4: Create the `/dominator` Claude skill and command

**Files:**
- Create: `.claude/skills/dominator/SKILL.md`
- Create: `.claude/commands/dominator.md`

**Interfaces:**
- Consumes: `dominator_*` MCP tools and the bundled paths.
- Produces: a skill any Claude Code agent can load and a slash command shortcut.

- [ ] **Step 1: Write the skill**

Create `.claude/skills/dominator/SKILL.md`:

```markdown
---
name: dominator
description: >-
  Drive the BlenderMCP Dominator bundle through the Blender MCP server.
  Use for procedural DomiNations asset generation, full-stack health checks,
  and guiding users through the bundled client/server game stack.
allowed-tools: Read, Bash
---

# BlenderMCP Dominator

## Overview

This skill controls the BlenderMCP Dominator bundle: a full DomiNations/OpenCivilizations project nested inside the Blender MCP add-on.

## Before every task

1. Make sure Blender is running and the Blender MCP add-on is enabled.
2. Run `dominator_health_check` via the MCP endpoint (default `http://127.0.0.1:8765/mcp`).
3. Report the overall status and any missing services to the user.

## Asset generation workflow

Use this sequence:

1. `dominator_setup_scene` — resolution, samples, age.
2. `dominator_build_unit` or `dominator_build_building` — unit/building, optional nation, age.
3. `dominator_apply_nation_palette` — if you need to change nation after building.
4. `dominator_render_asset` — absolute output PNG path.

## Game stack workflow

The bundled client/server are not started automatically. Direct the user to:

```bash
cd addon/blender_mcp_addon/dominator/client && npm install && npm run dev
cd addon/blender_mcp_addon/dominator/server && npm install && npm start
```

## Health check interpretation

- `ok`: everything required is present.
- `degraded`: optional services (MongoDB, Redis, Node) are missing; asset work still functions.
- `fail`: Blender MCP add-on or bundle files are missing. Do not proceed until fixed.
```

- [ ] **Step 2: Write the slash command**

Create `.claude/commands/dominator.md`:

```markdown
---
description: Activate the BlenderMCP Dominator skill and run a health check.
argument-hint: <optional request>
---

# /dominator

Load the `dominator` skill. Run `dominator_health_check` first, then ask the user what they want to build, render, or check.

$ARGUMENTS
```

- [ ] **Step 3: Commit**

```bash
git add .claude
git commit -m "feat: add /dominator Claude skill and slash command"
```

---

## Task 5: Update the build/install script to prune artifacts

**Files:**
- Modify: `scripts/install_addon.ps1`

**Interfaces:**
- Consumes: `addon/blender_mcp_addon/` source tree (now includes `dominator/`).
- Produces: a clean `build/blender_mcp_addon.zip` and installed add-on directory without `node_modules`/builds.

- [ ] **Step 1: Replace the zip/copy section**

Edit `scripts/install_addon.ps1` so the zip/install copy uses a staging directory and excludes artifacts.

Replace the block:

```powershell
if (Test-Path $zipPath) {
    Remove-Item $zipPath -Force
}

# Create zip archive directly
Compress-Archive -Path (Join-Path $addonSrc "*") -DestinationPath $zipPath -Force
```

with:

```powershell
$staging = Join-Path $buildDir "staging"
if (Test-Path $staging) {
    Remove-Item -Path $staging -Recurse -Force
}
New-Item -ItemType Directory -Path $staging | Out-Null
Copy-Item -Path (Join-Path $addonSrc "*") -Destination $staging -Recurse -Force

# Exclude large/build artifacts from the bundle
$excludeNames = @('node_modules', '.git', 'dist', 'build', '__pycache__', '.venv')
Get-ChildItem -Path $staging -Recurse -Directory |
    Where-Object { $excludeNames -contains $_.Name } |
    Remove-Item -Recurse -Force

Get-ChildItem -Path $staging -Recurse -File |
    Where-Object { $_.Name -like '.env*' -or $_.Name -eq '.gitignore' } |
    Remove-Item -Force

if (Test-Path $zipPath) {
    Remove-Item $zipPath -Force
}
Compress-Archive -Path (Join-Path $staging "*") -DestinationPath $zipPath -Force
Write-Host "Built: $zipPath"
```

Then replace the install copy line:

```powershell
Copy-Item -Path (Join-Path $addonSrc "*") -Destination $destDir -Recurse -Force
```

with:

```powershell
Copy-Item -Path (Join-Path $staging "*") -Destination $destDir -Recurse -Force
```

- [ ] **Step 2: Run the script**

```bash
pwsh ./scripts/install_addon.ps1
```

Expected: `build/blender_mcp_addon.zip` is created; no `node_modules` inside the zip.

- [ ] **Step 3: Verify zip contents**

```bash
unzip -l build/blender_mcp_addon.zip | grep node_modules || echo "node_modules excluded OK"
```

Expected: empty result.

- [ ] **Step 4: Commit**

```bash
git add scripts/install_addon.ps1
git commit -m "build: exclude node_modules/build artifacts from add-on zip"
```

---

## Task 6: Update documentation

**Files:**
- Modify: `README.md`
- Modify: `docs/tools_reference.md`
- Modify: `examples/mcp-configs.md`
- Create: `examples/dominator_workflow.md`

**Interfaces:**
- Consumes: new `dominator_*` tool schemas.
- Produces: user-facing docs describing the bundle.

- [ ] **Step 1: Update README.md**

Add a new top-level section near the tools table:

```markdown
## BlenderMCP Dominator Bundle

This repository also ships the full DomiNations/OpenCivilizations project nested inside the add-on as `blender_mcp_addon/dominator/`.

Additional tools:

| Tool | Purpose |
|------|---------|
| `dominator_health_check` | Verify add-on, bundle, MCP endpoint, Node/npm, MongoDB, Redis |
| `dominator_setup_scene` | Configure a Dominator render scene |
| `dominator_build_unit` | Build a procedural unit (e.g. `ranged_shooter`) |
| `dominator_build_building` | Build a procedural building (`wall`, `town_center`) |
| `dominator_render_asset` | Render the scene to PNG |
| `dominator_list_units` | List unit builders |
| `dominator_list_buildings` | List building builders |
| `dominator_apply_nation_palette` | Apply a nation material palette |
```

- [ ] **Step 2: Update docs/tools_reference.md**

Append a "Dominator Tools" section with the JSON schemas copied from `tools/dominator.py`.

- [ ] **Step 3: Update examples/mcp-configs.md**

Append:

```markdown
### BlenderMCP Dominator (Antigravity)

```json
{
  "mcpServers": {
    "blender-dominator": {
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```
```

- [ ] **Step 4: Create examples/dominator_workflow.md**

Create the file with:

```markdown
# BlenderMCP Dominator Workflow

1. Enable the add-on in Blender and start the MCP server.
2. In your MCP client:
   - `dominator_health_check`
   - `dominator_setup_scene` {"resolution": 512, "samples": 256, "age": "medieval"}
   - `dominator_build_unit` {"unit": "ranged_shooter", "nation": "romans", "age": "medieval"}
   - `dominator_render_asset` {"output_path": "C:/tmp/archer_romans.png"}
```

- [ ] **Step 5: Commit**

```bash
git add README.md docs/tools_reference.md examples/mcp-configs.md examples/dominator_workflow.md
git commit -m "docs: document dominator bundle, tools, and workflow"
```

---

## Task 7: Add tests for the Dominator tools

**Files:**
- Create: `addon/tests/test_dominator.py`

**Interfaces:**
- Consumes: `registry` and `tools.dominator` functions.
- Produces: passing tests for tool registration and health-check logic.

- [ ] **Step 1: Write the test file**

Create `addon/tests/test_dominator.py`:

```python
"""Tests for BlenderMCP Dominator tools (no Blender required)."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "addon"))

# The protocol test already installed a bpy stub; ensure it is present.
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
    with patch("blender_mcp_addon.tools.dominator._check_mcp_endpoint") as mock_mcp, \
         patch("blender_mcp_addon.tools.dominator._check_command") as mock_cmd, \
         patch("blender_mcp_addon.tools.dominator._check_socket") as mock_sock:
        mock_mcp.return_value = {"name": "mcp_endpoint", "status": "ok", "endpoint": "http://127.0.0.1:8765/mcp"}
        mock_cmd.return_value = {"name": "node", "status": "ok", "version": "v22.0.0"}
        mock_sock.return_value = {"name": "mongodb", "status": "unreachable", "error": "refused"}
        result = dominator._dominator_health_check_impl()

    assert result["overall"] in {"ok", "degraded"}
    names = {c["name"] for c in result["checks"]}
    assert "addon_path" in names
    assert "dominator_tree" in names
    assert "mcp_endpoint" in names
```

- [ ] **Step 2: Run the new tests**

```bash
pytest addon/tests/test_dominator.py -v
```

Expected: PASS.

- [ ] **Step 3: Run the full test suite**

```bash
pytest addon/tests -v
```

Expected: all PASS.

- [ ] **Step 4: Commit**

```bash
git add addon/tests/test_dominator.py
git commit -m "test: add dominator tool registration and health-check tests"
```

---

## Task 8: Lint and final verification

**Files:**
- Modify: any files flagged by ruff.

**Interfaces:**
- Consumes: all changed Python files.
- Produces: clean lint output.

- [ ] **Step 1: Run ruff**

```bash
ruff check addon/
```

Expected: no errors.

- [ ] **Step 2: Fix any lint issues**

If ruff reports issues, edit the flagged files and rerun until clean.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "style: ruff fixes for dominator bundle"
```

---

## Task 9: Push to the new repository

**Files:**
- Remote: `https://github.com/tattooinmtl/BlenderMCP_Dominator.git`

**Interfaces:**
- Consumes: the completed local branch.
- Produces: published repository.

- [ ] **Step 1: Add the new remote**

```bash
git remote add dominator https://github.com/tattooinmtl/BlenderMCP_Dominator.git
```

- [ ] **Step 2: Push**

```bash
git push -u dominator main
```

Expected: branch pushed to new repo.

- [ ] **Step 3: Report the URL**

Confirm the published URL is `https://github.com/tattooinmtl/BlenderMCP_Dominator`.

---

## Self-Review

### Spec coverage

| Spec section | Implementing task |
|--------------|-------------------|
| Bundle layout (nest under add-on) | Task 1 |
| New MCP tools | Task 2 |
| Health check spec | Task 2 |
| `/dominator` skill & command | Task 4 |
| Build/install pruning | Task 5 |
| Documentation updates | Task 6 |
| Tests | Task 7 |
| Push to new repo | Task 9 |

### Placeholder scan

- No `TBD`, `TODO`, or vague steps.
- Every code step contains concrete file content or exact commands.
- Health check includes exact ports and fallback behavior.

### Type consistency

- Tool functions return `dict[str, Any]` consistently.
- `_dominator_health_check_impl` returns `{"overall": str, "checks": list[dict]}` as specified.
- Tool schemas match function signatures.
