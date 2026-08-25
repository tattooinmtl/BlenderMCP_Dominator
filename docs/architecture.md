# Architecture

## Components

```
┌─────────────────────────────────────────────┐
│ Any MCP client                              │
│ (Antigravity, Cursor, Claude Desktop,       │
│  VS Code 1.101+, MiniMax Code, Windsurf,    │
│  Continue, Cline, OpenCode, Codex, …)       │
└──────────────────────�──────────────────────┘
                       │  MCP 2025-03-26 (Streamable HTTP, JSON-RPC 2.0)
                       │  http://127.0.0.1:8765/mcp
                       ▼
┌─────────────────────────────────────────────┐
│ Blender 5.2 LTS                             │
│ + Blender MCP add-on                        │
│   - bpy access                              │
│   - JSON-RPC handler                        │
│   - daemon thread HTTP                      │
└─────────────────────────────────────────────┘
```

The add-on is the only Blender-side component. The MCP client connects
to it over plain HTTP — there is no client-side plugin, no subprocess,
no socket pair to keep in sync.

## Why this shape

* **The add-on owns Blender state.** bpy is single-process and lives
  inside Blender. The only way to safely call it from a separate
  process is over a well-defined protocol, which is exactly what MCP
  gives us.
* **No lifecycle to babysit.** The add-on starts and stops itself with
  the user's preferences. The client side is a static config entry.
* **Client-agnostic.** Streamable HTTP is a transport every modern MCP
  client understands. No proprietary packaging per client.

## Request lifecycle

1. User types a message in their MCP client.
2. The agent decides to call a tool. The client's MCP layer POSTs a
   JSON-RPC 2.0 request to `http://127.0.0.1:8765/mcp`.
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

* Blender's `bpy` is mostly main-thread-only. The MCP HTTP server runs
  on a daemon thread.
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
| Upstream unreachable from client | Client gets a clean connection error. Add-on is unaffected. |

## Versioning

* `addon/blender_mcp_addon/__init__.py` `bl_info["version"]` is the
  add-on's SemVer. Bump it when the protocol or tool surface changes.
