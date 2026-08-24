"""Smoke tests for the parts of the add-on that don't need Blender.

We mock `bpy` so the package can be imported outside Blender, then
exercise:
  * the AST gate in `utils.safe_eval` (no protocol/JSON-RPC of our own
    anymore -- FastMCP handles that)
  * the async main-thread bridge's future/future plumbing
"""

from __future__ import annotations

import sys
import types
from pathlib import Path


# ---------------------------------------------------------------------------
# Mock `bpy` so the package can be imported outside Blender.
# ---------------------------------------------------------------------------

def _install_bpy_stub() -> None:
    if "bpy" in sys.modules:
        return
    bpy = types.ModuleType("bpy")
    bpy.__path__ = []

    class _Stub:  # noqa: D401 - tiny stub base
        pass

    bpy.types = types.SimpleNamespace(
        AddonPreferences=_Stub,
        Operator=_Stub,
        Panel=_Stub,
        Context=_Stub,
        Scene=_Stub,
        Object=_Stub,
        Material=_Stub,
        NodeTree=_Stub,
    )
    bpy.props = types.SimpleNamespace(
        StringProperty=lambda **k: None,
        IntProperty=lambda **k: None,
        BoolProperty=lambda **k: None,
        PointerProperty=lambda **k: None,
    )
    bpy.utils = types.SimpleNamespace(
        register_class=lambda cls: None,
        unregister_class=lambda cls: None,
    )
    bpy.app = types.SimpleNamespace(
        timers=types.SimpleNamespace(register=lambda *a, **k: None),
        handler=types.SimpleNamespace(),
    )
    bpy.context = types.SimpleNamespace(
        scene=types.SimpleNamespace(),
        preferences=types.SimpleNamespace(addons={}),
        view_layer=types.SimpleNamespace(),
        screen=types.SimpleNamespace(),
    )
    bpy.ops = types.SimpleNamespace()
    bpy.data = types.SimpleNamespace()
    sys.modules["bpy"] = bpy
    sys.modules["bpy.types"] = bpy.types
    sys.modules["bpy.props"] = bpy.props
    sys.modules["bpy.utils"] = bpy.utils


_install_bpy_stub()

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "addon"))

from blender_mcp_addon import tools  # noqa: E402
from blender_mcp_addon.server.mcp_server import MCPHTTPHandler, registry  # noqa: E402
from blender_mcp_addon.utils.safe_eval import CodeRejected, validate  # noqa: E402


# ---------------------------------------------------------------------------
# safe_eval
# ---------------------------------------------------------------------------

def test_validate_safe_code_passes() -> None:
    validate("bpy.data.objects.new('X', None)")


def test_validate_rejects_import_os() -> None:
    try:
        validate("import os")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


def test_validate_rejects_import_from_os() -> None:
    try:
        validate("from os.path import join")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


def test_validate_rejects_open_call() -> None:
    try:
        validate("open('/etc/passwd')")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


def test_validate_rejects_os_system() -> None:
    try:
        validate("os.system('rm -rf /')")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


def test_validate_rejects_dunder_import() -> None:
    try:
        validate("__import__('os')")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


def test_validate_rejects_syntax_error() -> None:
    try:
        validate("def :")
    except CodeRejected:
        return
    raise AssertionError("expected CodeRejected")


# ---------------------------------------------------------------------------
# Tool Registry & JSON-RPC Protocol Tests
# ---------------------------------------------------------------------------

def test_tools_registered_count() -> None:
    tools_list = registry.list_tools()
    assert len(tools_list) >= 10, f"Expected at least 10 registered tools, found {len(tools_list)}"
    tool_names = {t["name"] for t in tools_list}
    expected = {
        "get_addon_info",
        "scene_info",
        "frame_get",
        "frame_set",
        "list_objects",
        "get_object",
        "create_object",
        "delete_object",
        "transform_object",
        "set_material",
        "set_texture",
        "add_modifier",
        "remove_modifier",
        "render_image",
        "screenshot_viewport",
        "execute_python",
        "import_asset",
        "export_asset",
    }
    assert expected.issubset(tool_names), f"Missing tools: {expected - tool_names}"


def test_mcp_initialize_request() -> None:
    handler = MCPHTTPHandler.__new__(MCPHTTPHandler)
    req = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    resp = handler._handle_single_request(req)
    assert resp is not None
    assert resp["id"] == 1
    assert "capabilities" in resp["result"]
    assert resp["result"]["serverInfo"]["name"] == "blender-mcp"


def test_mcp_tools_list_request() -> None:
    handler = MCPHTTPHandler.__new__(MCPHTTPHandler)
    req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    resp = handler._handle_single_request(req)
    assert resp is not None
    assert resp["id"] == 2
    assert "tools" in resp["result"]
    assert len(resp["result"]["tools"]) >= 10


def test_mcp_ping_request() -> None:
    handler = MCPHTTPHandler.__new__(MCPHTTPHandler)
    req = {"jsonrpc": "2.0", "id": 3, "method": "ping", "params": {}}
    resp = handler._handle_single_request(req)
    assert resp is not None
    assert resp["id"] == 3
    assert resp["result"] == {}


# ---------------------------------------------------------------------------
# Mini runner
# ---------------------------------------------------------------------------

def _run_all() -> int:
    funcs = [(name, fn) for name, fn in globals().items() if name.startswith("test_") and callable(fn)]
    failures = 0
    for name, fn in funcs:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as exc:
            print(f"FAIL  {name}: {exc}")
            failures += 1
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR {name}: {exc}")
            failures += 1
    print(f"\n{len(funcs) - failures}/{len(funcs)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(_run_all())
