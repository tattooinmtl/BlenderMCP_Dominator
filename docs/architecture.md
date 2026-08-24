# Architecture

## Components

```
┌─────────────────────────────┐
│ MiniMax Code (or any MCP    │
│ client: Claude Desktop,     │
│ Cursor, MCP Inspector)      │
└──────────────┬──────────────┘
               │  MCP 2025-03-26 (Streamable HTTP, JSON-RPC 2.0)
               │  http://127.0.0.1:8765/mcp
               ▼
┌─────────────────────────────┐
│ MiniMax Plugin V1           │
│ C:/Users/.../.minimax/      │
│   plugins/blender-mcp/      │
│ (thin client: just a URL)   │
└──────────────┬──────────────┘
               │  HTTP POST /mcp
               ▼
┌─────────────────────────────┐
│ Blender 5.2 LTS             │
│ + Blender MCP add-on        │
│   - bpy access              │
│   - JSON-RPC handler        │
│   - daemon thread HTTP      │
└─────────────────────────────┘
```

## Why this split

* **The add-on owns Blender state.** bpy is single-process and lives inside
  Blender. The only way to safely call it from a separate process is over
  a well-defined protocol, which is exactly what MCP gives us.
* **The plugin is a thin client.** A 96-byte JSON file pointing at the
  running server. If Blender isn't running, the client gets a clean
  connection error instead of a hung subprocess.
* **No lifecycle to babysit.** The plugin doesn't spawn anything. The
  add-on starts and stops itself with the user's preferences.

## Request lifecycle

1. User types a message in MiniMax Code.
2. The agent decides to call a tool. The MiniMax Plugin V1's MCP client
   POSTs a JSON-RPC 2.0 request to `http://127.0.0.1:8765/mcp`.
3. The add-on's `StreamableHTTPHandler` reads the body, parses it, and
   hands it to `MCPServer.handle_request`.
4. `MCPServer` dispatches `initialize` / `tools/list` / `tools/call` /
   `ping` / `notifications/*`.
5. For `tools/call`, the registry looks up the tool handler and calls it
   with the user's arguments. Handlers use `bpy` directly.
6. The handler returns a dict with `content` and optional
   `structuredContent`. The server wraps it in a JSON-RPC response and
   sends it back as either `application/json` or `text/event-stream`,
   depending on the `Accept` header.

## Threading

* Blender's `bpy` is mostly main-thread-only. The MCP HTTP server runs on
  a daemon thread.
* Handlers that touch `bpy` use `bpy.app.timers` to hop back to the main
  thread for write operations. (Read operations on `bpy` are
  best-effort — some agents may need explicit `bpy.app.handlers` for
  progress feedback in the future.)

## Failure modes

| Failure | Behavior |
| --- | --- |
| Port in use | `start()` raises, operator reports `ERROR`, state goes to `ERROR`. |
| Auth token mismatch | HTTP 401, `tools/call` never reached. |
| Unknown tool | `tools/call` returns `MCPErrorCode.TOOL_NOT_FOUND` with `isError: true`. |
| `bpy` access on wrong thread | The add-on attempts the call; if Blender complains, the tool returns `isError: true` with the bpy message. |
| `execute_python` rejected | The tool returns `Rejected: <reason>` with `isError: true`. |

## Versioning

* `addon/blender_mcp_addon/__init__.py` `bl_info["version"]` is the
  add-on's SemVer.
* `connector/.minimax-plugin/plugin.json` `version` is the plugin's
  SemVer. The install script does not auto-bump — bump manually when
  shipping a meaningful change to either side.
