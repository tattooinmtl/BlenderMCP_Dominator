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
