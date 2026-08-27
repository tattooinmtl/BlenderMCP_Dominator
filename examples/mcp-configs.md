# MCP client configs

The Blender add-on serves a streamable-HTTP MCP endpoint at
`http://127.0.0.1:8765/mcp`. Every modern MCP client can talk to it —
paste the matching block into your client's MCP config and you're done.

All snippets assume:

- the add-on is enabled and the server is started in Blender (default port `8765`)
- Blender is running on the same machine as the client
- you have **no** `auth_token` set in the add-on preferences (loopback-only is fine)
  - if you do set a token, see the "Auth token" section below

## Antigravity (VS Code fork)

Antigravity is built on VS Code and supports the `url` form natively:

```json
{
  "mcpServers": {
    "blender": { "url": "http://127.0.0.1:8765/mcp" }
  }
}
```

If your build rejects `url`, use the proxy-bundle + bridge fallback:

```json
{
  "mcpServers": {
    "blender": {
      "command": "node",
      "args": [
        "<path>\\mcp_proxy_bundle.js",
        "blender"
      ]
    }
  }
}
```

`<path>` is the directory containing the bundled `mcp_proxy_bundle.js`
(under your Antigravity install's `extensions/.../mcp_servers/cli/`).
The second argument (`"blender"`) becomes the named-pipe id
`\\.\pipe\datacloud-mcp-blender`; the bridge in
`scripts/blender_mcp_proxy.js` listens there by default. Start it with
`pwsh ./scripts/start_blender_mcp_bridge.ps1 start`.

## Cursor

In `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "blender": { "url": "http://127.0.0.1:8765/mcp" }
  }
}
```

## Claude Desktop

In `~/Library/Application Support/Claude/claude_desktop_config.json`
(macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "blender": { "url": "http://127.0.0.1:8765/mcp" }
  }
}
```

## VS Code 1.101+ (GitHub Copilot)

In `~/.vscode/mcp.json` (workspace or user):

```json
{
  "servers": {
    "blender": { "url": "http://127.0.0.1:8765/mcp" }
  }
}
```

(`servers` is the VS Code MCP key; `mcpServers` is accepted as an alias.)

## MiniMax Code (and other MiniMax-fork clients)

MiniMax's MCP client uses the same `url` form:

```json
{
  "mcpServers": {
    "blender": { "url": "http://127.0.0.1:8765/mcp" }
  }
}
```

If your build uses MiniMax's Plugin V1 packaging instead, the descriptor
is just `{name, transport, url}`:

```json
{
  "name": "blender",
  "transport": "streamable-http",
  "url": "http://127.0.0.1:8765/mcp"
}
```

## Windsurf / Continue / Cline / OpenCode / Codex

All of these accept the same `mcpServers`/`url` shape. Pick whichever
path your client expects and use the snippet from above.

## MCP Inspector (debugging)

The Inspector is a stdio client — pipe JSON-RPC to it via a tiny
stdio-to-HTTP relay, or run it with `--server-url`:

```powershell
npx @modelcontextprotocol/inspector --server-url http://127.0.0.1:8765/mcp
```

## Auth token

If you've set an `auth_token` in the add-on preferences (Edit →
Preferences → Add-ons → Blender MCP), every request needs
`Authorization: Bearer <token>`. Most MCP clients accept a per-server
`headers` field:

```json
{
  "mcpServers": {
    "blender": {
      "url": "http://127.0.0.1:8765/mcp",
      "headers": { "Authorization": "Bearer your-secret-here" }
    }
  }
}
```

If your client doesn't support `headers`, use the Antigravity bridge
(`scripts/blender_mcp_proxy.js`) and set `BLENDER_MCP_TOKEN=<token>`
in the environment before launching it — the bridge injects the header
on every request.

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
