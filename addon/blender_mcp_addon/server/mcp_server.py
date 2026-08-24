"""Blender MCP Server — Zero-dependency stdlib-based MCP bridge for Blender.

This module implements the Model Context Protocol (MCP) JSON-RPC 2.0 specification
using only Python's standard library (http.server, json, threading).
No external packages (fastmcp, pydantic, uvicorn) are required, ensuring 100%
compatibility with Blender's bundled Python on any platform.
"""

from __future__ import annotations

import json
import logging
import threading
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from typing import Any, Callable

import bpy

log = logging.getLogger("blender_mcp.server")

# ---------------------------------------------------------------------------
# Public metadata
# ---------------------------------------------------------------------------

SERVER_NAME = "blender-mcp"
SERVER_VERSION = "0.4.0"
PROTOCOL_VERSION = "2024-11-05"
SERVER_INSTRUCTIONS = (
    "Drive Blender over MCP. Always call `get_addon_info` first to discover "
    "capabilities and scene state. Tools touching bpy execute on Blender's main thread."
)


# ---------------------------------------------------------------------------
# Tool Registry
# ---------------------------------------------------------------------------

class ToolDefinition:
    def __init__(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: Callable[..., Any],
    ) -> None:
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.handler = handler

    def to_mcp_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any] | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        if input_schema is None:
            input_schema = {"type": "object", "properties": {}}

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            self._tools[name] = ToolDefinition(
                name=name,
                description=description.strip(),
                input_schema=input_schema,
                handler=func,
            )
            return func

        return decorator

    def tool(
        self,
        name: str | None = None,
        description: str | None = None,
        input_schema: dict[str, Any] | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator for registering tools."""
        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            tool_name = name or func.__name__
            tool_desc = description or (func.__doc__ or "").strip()
            schema = input_schema or getattr(func, "_input_schema", None)
            if schema is None:
                schema = {"type": "object", "properties": {}}
            self._tools[tool_name] = ToolDefinition(
                name=tool_name,
                description=tool_desc,
                input_schema=schema,
                handler=func,
            )
            return func
        return decorator

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self) -> list[dict[str, Any]]:
        return [t.to_mcp_dict() for t in self._tools.values()]


# Global tool registry singleton
registry = ToolRegistry()
mcp = registry  # Alias for backward-compatible imports


# ---------------------------------------------------------------------------
# Main-Thread Execution Bridge (via bpy.app.timers)
# ---------------------------------------------------------------------------

class _MainThreadTimeoutError(RuntimeError):
    """Raised when a main-thread task didn't complete within the timeout."""


def run_on_main(func: Callable[..., Any], *args: Any, timeout: float = 30.0, **kwargs: Any) -> Any:
    """Execute `func(*args, **kwargs)` synchronously on Blender's main thread.

    Uses `bpy.app.timers` to schedule execution into Blender's event loop,
    waiting on a `threading.Event` in the caller thread.
    """
    event = threading.Event()
    result_holder: dict[str, Any] = {"result": None, "error": None}

    def _invoke() -> None:
        try:
            result_holder["result"] = func(*args, **kwargs)
        except BaseException as exc:
            result_holder["error"] = exc
        finally:
            event.set()
        return None  # Unregister timer

    # Register timer with Blender
    try:
        bpy.app.timers.register(_invoke)
    except Exception as exc:
        raise RuntimeError(f"Failed to register task with bpy.app.timers: {exc}") from exc

    # Wait for completion on caller thread
    finished = event.wait(timeout=timeout)
    if not finished:
        raise _MainThreadTimeoutError(
            f"Task '{func.__name__}' did not complete within {timeout:.1f}s on Blender's main thread."
        )

    if result_holder["error"] is not None:
        raise result_holder["error"]

    return result_holder["result"]


# ---------------------------------------------------------------------------
# MCP HTTP & JSON-RPC Handler
# ---------------------------------------------------------------------------

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class MCPHTTPHandler(BaseHTTPRequestHandler):
    """HTTP Request handler supporting JSON-RPC 2.0 and MCP endpoints."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    def _set_headers(self, status: int = 200, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_OPTIONS(self) -> None:
        """Handle CORS pre-flight requests."""
        self._set_headers(200)

    def do_GET(self) -> None:
        """Handle status probe, SSE connection, or health check."""
        path = self.path.split("?")[0]
        if path in ("/sse", "/mcp/sse"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            endpoint_msg = "event: endpoint\ndata: /messages\n\n"
            try:
                self.wfile.write(endpoint_msg.encode("utf-8"))
                self.wfile.flush()
            except Exception:
                pass
            return

        self._set_headers(200, "application/json")
        info = {
            "status": "ok",
            "server": SERVER_NAME,
            "version": SERVER_VERSION,
            "protocolVersion": PROTOCOL_VERSION,
            "tools_count": len(registry._tools),
        }
        self.wfile.write(json.dumps(info, indent=2).encode("utf-8"))

    def do_POST(self) -> None:
        """Handle JSON-RPC 2.0 POST requests."""
        auth_token = getattr(self.server, "auth_token", "")
        if auth_token:
            auth_header = self.headers.get("Authorization", "")
            expected = f"Bearer {auth_token}"
            if auth_header != expected:
                self._set_headers(401)
                self.wfile.write(json.dumps({"error": "Unauthorized"}).encode("utf-8"))
                return

        content_length = int(self.headers.get("Content-Length", 0))
        if content_length <= 0:
            self._set_headers(400)
            self.wfile.write(json.dumps({"error": "Empty body"}).encode("utf-8"))
            return

        try:
            body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(body)
        except Exception as exc:
            self._set_headers(400)
            err_resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            self.wfile.write(json.dumps(err_resp).encode("utf-8"))
            return

        if isinstance(data, list):
            responses = [self._handle_single_request(req) for req in data]
            responses = [r for r in responses if r is not None]
            self._set_headers(200)
            self.wfile.write(json.dumps(responses).encode("utf-8"))
        else:
            resp = self._handle_single_request(data)
            if resp is None:
                self._set_headers(204)
            else:
                self._set_headers(200)
                self.wfile.write(json.dumps(resp).encode("utf-8"))

    def _handle_single_request(self, req: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(req, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}

        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})

        if req_id is None and method in ("notifications/initialized", "notifications/cancelled"):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                    },
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": SERVER_VERSION,
                    },
                    "instructions": SERVER_INSTRUCTIONS,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": registry.list_tools(),
                },
            }

        if method == "tools/call":
            tool_name = params.get("name")
            tool_args = params.get("arguments", {})
            if isinstance(tool_args, dict) and "params" in tool_args and len(tool_args) == 1:
                inner = tool_args["params"]
                if isinstance(inner, dict):
                    tool_args = inner

            tool_def = registry.get(tool_name)
            if tool_def is None:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: Tool '{tool_name}' not found."}],
                        "isError": True,
                    },
                }

            try:
                if isinstance(tool_args, dict):
                    result = tool_def.handler(**tool_args)
                else:
                    result = tool_def.handler(tool_args)

                if isinstance(result, (dict, list)):
                    text_content = json.dumps(result, indent=2)
                else:
                    text_content = str(result)

                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": text_content}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                tb = traceback.format_exc()
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error executing tool '{tool_name}': {exc}\n{tb}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method '{method}' not found"},
        }


# ---------------------------------------------------------------------------
# Server Lifecycle Management
# ---------------------------------------------------------------------------

class ServerState:
    STOPPED = "STOPPED"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    ERROR = "ERROR"

    def __init__(self, name: str) -> None:
        self.name = name


STATE_STOPPED = ServerState("STOPPED")
STATE_STARTING = ServerState("STARTING")
STATE_RUNNING = ServerState("RUNNING")
STATE_ERROR = ServerState("ERROR")


class BlenderMCPServer:
    """Process-wide MCP HTTP server controller."""

    def __init__(self) -> None:
        self._state: ServerState = STATE_STOPPED
        self._server: ThreadedHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._endpoint: str = ""

    @property
    def state(self) -> ServerState:
        return self._state

    @property
    def endpoint(self) -> str:
        return self._endpoint

    def start(self, host: str = "127.0.0.1", port: int = 8765, auth_token: str = "") -> None:
        if self._state == STATE_RUNNING:
            return

        self._state = STATE_STARTING
        try:
            self._server = ThreadedHTTPServer((host, port), MCPHTTPHandler)
            setattr(self._server, "auth_token", auth_token)

            self._thread = threading.Thread(
                target=self._server.serve_forever,
                name="blender-mcp-http",
                daemon=True,
            )
            self._thread.start()
            self._endpoint = f"http://{host}:{port}/mcp"
            self._state = STATE_RUNNING
            print(f"[Blender MCP] Server listening on {self._endpoint}", flush=True)
        except Exception as exc:
            self._state = STATE_ERROR
            self._endpoint = ""
            print(f"[Blender MCP] Failed to start server on {host}:{port}: {exc}", flush=True)
            raise

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None

        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

        self._state = STATE_STOPPED
        self._endpoint = ""
        print("[Blender MCP] Server stopped.", flush=True)


__all__ = (
    "SERVER_NAME",
    "SERVER_VERSION",
    "SERVER_INSTRUCTIONS",
    "PROTOCOL_VERSION",
    "BlenderMCPServer",
    "ServerState",
    "STATE_STOPPED",
    "STATE_STARTING",
    "STATE_RUNNING",
    "STATE_ERROR",
    "registry",
    "mcp",
    "run_on_main",
    "_MainThreadTimeoutError",
)
