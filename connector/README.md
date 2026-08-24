# Blender MCP — MiniMax Plugin V1

This directory is the source for a local **MiniMax Plugin V1** that connects
MiniMax Code to the Blender add-on's MCP server.

## Install (via the repo script)

```powershell
pwsh ../scripts/install_connector.ps1
```

This copies this whole `connector/` folder into
`C:/Users/<you>/.minimax/plugins/blender-mcp/`. MiniMax Code auto-discovers
local plugins — no restart needed.

## What MiniMax Code sees

A single MCP server named `blender` with `transport: streamable-http` pointing
at the running Blender add-on. The server exposes the full tool set from
[`../docs/tools_reference.md`](../docs/tools_reference.md).

## Requirements

* Blender 5.2 LTS running with the `Blender MCP` add-on enabled and the
  server started (default port `8765`).
* The add-on defaults to binding `127.0.0.1`, so the connector only works on
  the same machine as Blender.

## Files

| Path | Purpose |
| --- | --- |
| `.minimax-plugin/plugin.json` | Plugin manifest. |
| `servers/blender.mcp.json` | MCP server descriptor (streamable-http). |
| `icon.png` | Plugin icon. Bundled placeholder — `scripts/install_connector.ps1` may swap it for a real category icon if you point it at your MiniMax skills dir. |
| `README.md` | This file. |

## Verifying after install

In a MiniMax Code chat:

> Use the blender connector: ping.

The agent should call `tools/call` on the `blender` MCP server's `ping` tool
and report an empty successful result.
