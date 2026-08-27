# BlenderMCP Dominator — Bundle Design

## Goal

Fuse the full `dominations-master` (OpenCivilizations / DomiNations) project with the Blender MCP add-on so the combined package installs as one Blender add-on and can be driven by any MCP-capable agent. Add a new `/dominator` skill/command that knows how to connect to the Blender MCP server, runs a full-stack health check, and exposes DomiNations procedural asset generation as MCP tools.

After implementation the repository will be pushed to:
`https://github.com/tattooinmtl/BlenderMCP_Dominator.git`
as **BlenderMCP Dominator**.

---

## 1. Bundle Layout

```text
blender_addon_mcp/
├── addon/
│   └── blender_mcp_addon/
│       ├── __init__.py
│       ├── server/
│       ├── tools/
│       │   ├── __init__.py          # imports dominator module
│       │   ├── dominator.py         # new MCP tools
│       │   └── ...
│       └── dominator/               # full DomiNations tree (renamed from dominations-master)
│           ├── client/
│           ├── server/
│           ├── shared/
│           ├── blender/
│           ├── docs/
│           ├── .claude/
│           ├── README.md
│           └── ...
├── .claude/
│   ├── skills/
│   │   └── dominator/
│   │       └── SKILL.md             # agent instructions
│   └── commands/
│       └── dominator.md             # /dominator slash command
├── docs/
│   ├── superpowers/specs/2026-08-27-dominator-bundle-design.md
│   ├── tools_reference.md           # updated with dominator_* tools
│   └── ...
├── examples/
│   ├── mcp-configs.md               # updated with Dominator snippet
│   └── dominator_workflow.md        # example workflow
├── scripts/
│   └── install_addon.ps1            # updated to exclude node_modules/build artifacts
├── pyproject.toml
└── README.md
```

The existing top-level `dominations-master/` directory is moved/renamed to `addon/blender_mcp_addon/dominator/` so it ships inside the Blender-installable `.zip`.

---

## 2. New MCP Tool Surface

A new module `addon/blender_mcp_addon/tools/dominator.py` registers these tools using the existing `registry.tool()` decorator.

| Tool | Description |
|------|-------------|
| `dominator_health_check` | Full-stack health check: add-on path, bundle tree, MCP endpoint, Node/npm, MongoDB, Redis. |
| `dominator_setup_scene` | Clear scene and configure Cycles, camera, lighting, ground, compositing. |
| `dominator_build_unit` | Build a procedural unit. Initial implementation: `ranged_shooter`. |
| `dominator_build_building` | Build a procedural building if a builder script exists. |
| `dominator_render_asset` | Render current scene to a PNG path. |
| `dominator_list_units` | List available unit builders. |
| `dominator_apply_nation_palette` | Override banner/gold/trim materials for a nation. |

All bpy-touching handlers use `run_on_main(...)` from `..server`.

---

## 3. Health Check Specification

`dominator_health_check` returns a structured JSON object:

```json
{
  "overall": "ok | degraded | fail",
  "checks": [
    {"name": "addon_path", "status": "ok", "path": "..."},
    {"name": "dominator_tree", "status": "ok", "missing": []},
    {"name": "mcp_endpoint", "status": "ok", "endpoint": "http://127.0.0.1:8765/mcp"},
    {"name": "node", "status": "ok", "version": "v22.x"},
    {"name": "mongodb", "status": "unreachable", "message": "..."},
    {"name": "redis", "status": "ok", "message": "PONG"}
  ]
}
```

Checks:

1. **Add-on path** — `addon/blender_mcp_addon/__init__.py` exists.
2. **Dominator tree** — key files exist:
   - `dominator/blender/lib/scene_setup.py`
   - `dominator/blender/units/ranged_shooter.py`
   - `dominator/client/package.json`
   - `dominator/server/package.json`
   - `dominator/shared/package.json`
3. **MCP endpoint** — GET `http://<host>:<port>/mcp` returns `status: ok`.
4. **Node/npm** — `node --version` and `npm --version` succeed.
5. **MongoDB** — socket connect to `127.0.0.1:27017`, or `mongosh --eval "db.adminCommand({ping:1})"`.
6. **Redis** — socket connect to `127.0.0.1:6379`, or `redis-cli ping`.

MongoDB/Redis are treated as **optional for asset work**; if unreachable the report is `degraded`, not a hard failure.

---

## 4. `/dominator` Skill & Slash Command

### Skill — `.claude/skills/dominator/SKILL.md`

- **Name:** `dominator`
- **Description:** Drive the BlenderMCP Dominator bundle through the Blender MCP server.
- **Instructions:**
  1. Before any task, call `dominator_health_check` and report the result.
  2. Connect to the Blender MCP endpoint (default `http://127.0.0.1:8765/mcp`) using `tools/call`.
  3. For procedural assets use the sequence: `dominator_setup_scene` → `dominator_build_unit` / `dominator_build_building` → `dominator_render_asset`.
  4. For the full game stack, point the user to `addon/blender_mcp_addon/dominator/client` and `.../server` and run `npm install && npm run dev` (or `npm start`).
  5. If a service is missing, tell the user exactly how to start it.

### Slash Command — `.claude/commands/dominator.md`

- **Command:** `/dominator`
- **Behavior:** Load the dominator skill and begin with a health check, then ask the user what to build/render/check.

These are client-agnostic where possible; the primary integration surface remains the MCP tools so VS Code Antigravity, Copilot, Cursor, Claude Desktop, etc. can all use the bundle.

---

## 5. Build, Install & Packaging

`scripts/install_addon.ps1` is updated to produce a clean add-on `.zip`:

- Source: `addon/blender_mcp_addon/` (now includes `dominator/`).
- Exclude from zip/copy:
  - `node_modules/`
  - `.git/`
  - `dist/`
  - `build/`
  - `.env*`
  - `package-lock.json` (optional; can be kept if desired)
- Output: `build/blender_mcp_addon.zip`
- Install: copy tree into `%APPDATA%\Blender Foundation\Blender\<version>\scripts\addons\blender_mcp_addon\`.

No changes to the manual Blender Preferences → Add-ons → Install from zip flow.

---

## 6. Documentation

- `docs/tools_reference.md` — add schema entries for every `dominator_*` tool.
- `examples/mcp-configs.md` — add a Dominator-ready config snippet.
- `examples/dominator_workflow.md` — end-to-end example: health check → scene setup → build archer → render.
- `README.md` — update project name, description, and quickstart to mention the Dominator bundle.

---

## 7. Tests & Verification

- Add `addon/tests/test_dominator.py`:
  - Test that `dominator_*` tools are registered in the registry.
  - Test health-check logic with mocked `subprocess.run` and `socket` calls.
- Run `pytest addon/tests/ -v`.
- Run `ruff check addon/`.
- Run the build script and verify the zip contains the `dominator/` tree without `node_modules`.

---

## 8. Push Plan

After all tests pass:

1. Commit the changes.
2. Add remote `https://github.com/tattooinmtl/BlenderMCP_Dominator.git`.
3. Push the current branch to the new repository.

The new repository will be named **BlenderMCP Dominator**.

---

## 9. Out of Scope

- No modifications to DomiNations game logic (client/server mechanics, combat, economy).
- No bug fixes in pre-existing DomiNations code unless they block the bundle from loading.
- No provisioning or configuration of MongoDB/Redis services — only connectivity checks.
- No migration of `dominations-master/.claude/hooks` to the repo root; they remain scoped to the nested project.

---

## 10. Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Add-on `.zip` becomes large due to game assets. | Exclude `node_modules`/builds; keep only runtime-needed assets. |
| `dominations-master/.claude/settings.json` contains hardcoded Linux paths. | Do not merge it to repo root; leave it nested. |
| MongoDB/Redis not running on user's machine. | Health check reports them as optional/degraded. |
| Building scripts may require Blender 5.x APIs not present in 4.x. | Test on target Blender version; gate behind version checks if needed. |

---

*Approved by user on 2026-08-27.*
