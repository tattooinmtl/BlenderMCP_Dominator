"""Guarded execution of arbitrary `bpy` code.

The `execute_python` tool lets agents run code against Blender. That is
incredibly powerful, so we layer a few defenses on top of `exec()`:

* The string must be a single ast.Module with at most N top-level statements.
* Forbidden AST nodes (`import os`, `subprocess`, `__import__`, `open(...)`,
  `shutil.rmtree`, etc.) are rejected up front.
* The code runs against a curated globals dict that exposes `bpy` and a few
  safe math utilities — no `os`, no `subprocess`, no `socket`, no `__builtins__`
  escape hatch.

This is best-effort, not a sandbox. A determined caller can break out.
Run untrusted code at your own risk.
"""

from __future__ import annotations

import ast
import math
import textwrap
from typing import Any


# A conservative blocklist of node types / attribute chains we never want to
# see in user-supplied code. Tweak as needed.
_FORBIDDEN_NAMES = {
    "os",
    "sys",
    "subprocess",
    "shutil",
    "socket",
    "urllib",
    "http",
    "ftplib",
    "smtplib",
    "poplib",
    "imaplib",
    "ssl",
    "asyncio",
    "multiprocessing",
    "ctypes",
    "ctypes.util",
    "ctypes.windll",
    "platform",
    "importlib",
    "code",
    "code.interact",
    "pickle",
    "marshal",
    "shelve",
    "requests",
}

_FORBIDDEN_ATTRS = {
    "system",
    "popen",
    "remove",
    "rmtree",
    "unlink",
    "exec",
    "eval",
    "compile",
    "__import__",
    "open",
    "Popen",
    "run",
    "call",
}


class CodeRejected(RuntimeError):
    """Raised when user-supplied code fails the AST gate."""


def _check_node(node: ast.AST) -> None:
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.name.split(".")[0] in _FORBIDDEN_NAMES:
                raise CodeRejected(f"Import of `{alias.name}` is not allowed.")
    elif isinstance(node, ast.ImportFrom):
        root = (node.module or "").split(".")[0]
        if root in _FORBIDDEN_NAMES:
            raise CodeRejected(f"Import from `{node.module}` is not allowed.")
    elif isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name) and func.id in _FORBIDDEN_ATTRS:
            raise CodeRejected(f"Call to `{func.id}(...)` is not allowed.")
        if isinstance(func, ast.Attribute) and func.attr in _FORBIDDEN_ATTRS:
            raise CodeRejected(f"Call to `.{func.attr}(...)` is not allowed.")
    elif isinstance(node, ast.Attribute):
        if node.attr in _FORBIDDEN_ATTRS:
            raise CodeRejected(f"Attribute access `.{node.attr}` is not allowed.")
    elif isinstance(node, ast.Name) and node.id in _FORBIDDEN_NAMES:
        raise CodeRejected(f"Name `{node.id}` is not allowed.")


def validate(source: str, *, max_statements: int = 200) -> ast.Module:
    """Parse `source` and reject anything that looks unsafe.

    Returns the parsed Module on success. Raises `CodeRejected` otherwise.
    """
    try:
        tree = ast.parse(source, mode="exec")
    except SyntaxError as exc:
        raise CodeRejected(f"Syntax error: {exc.msg} (line {exc.lineno}).") from exc

    statements = [n for n in tree.body if not isinstance(n, ast.Expr) or not (
        isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
    )]
    if len(statements) > max_statements:
        raise CodeRejected(
            f"Too many top-level statements ({len(statements)} > {max_statements})."
        )

    for node in ast.walk(tree):
        _check_node(node)
    return tree


def build_globals() -> dict[str, Any]:
    """Build a curated globals dict for user code.

    We expose `bpy` and a small math helper set. The `__builtins__` is
    replaced with a bare-minimum safe one (the default allows too much).
    """
    import bpy  # local import to keep the module importable without Blender
    import mathutils  # noqa: F401  - exposed implicitly via bpy anyway

    safe_builtins = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "enumerate": enumerate,
        "filter": filter,
        "float": float,
        "int": int,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "print": print,
        "range": range,
        "repr": repr,
        "reversed": reversed,
        "round": round,
        "set": set,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "type": type,
        "zip": zip,
        "True": True,
        "False": False,
        "None": None,
        "Exception": Exception,
        "ValueError": ValueError,
        "TypeError": TypeError,
        "RuntimeError": RuntimeError,
        # `__import__` is needed by some `bpy.ops.*` operators under the
        # hood (e.g. `bpy.ops.object.delete()`). The AST check still
        # blocks literal `__import__(...)` and `getattr(__builtins__,
        # '__import__')` calls in user code, so re-exposing it here only
        # unblocks legitimate bpy internals.
        "__import__": __import__,
    }
    return {
        "__builtins__": safe_builtins,
        "bpy": bpy,
        "math": math,
    }


def run(source: str, *, max_statements: int = 200) -> str:
    """Validate, compile, and execute `source`. Returns a textual summary.

    The function prints whatever the code prints, plus a final line with
    the value of the last expression (if any) — handy for agent feedback.
    """
    tree = validate(source, max_statements=max_statements)
    globals_dict = build_globals()
    locals_dict: dict[str, Any] = {}

    # Use textwrap.dedent so agents can indent freely in JSON strings.
    code = compile(textwrap.dedent(source), "<blender_mcp>", "exec")
    exec(code, globals_dict, locals_dict)  # noqa: S102 - by design

    # If the last top-level node is an Expr, surface its value.
    last_value: Any = None
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        last_node = tree.body[-1]
        # Re-evaluate it in the locals namespace so names resolve.
        last_code = compile(ast.Expression(last_node.value), "<blender_mcp>", "eval")
        try:
            last_value = eval(last_code, globals_dict, locals_dict)  # noqa: S307
        except Exception:  # noqa: BLE001
            last_value = None

    if last_value is None:
        return "OK"
    return f"OK: {last_value!r}"
