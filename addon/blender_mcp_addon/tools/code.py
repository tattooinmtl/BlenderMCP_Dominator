"""Code execution tool -- guarded `exec()` over the bpy API."""

from __future__ import annotations

from ..server import mcp, run_on_main
from ..utils.safe_eval import CodeRejected, run as safe_run


def _execute_python_impl(code: str) -> dict:
    try:
        return {"result": safe_run(code)}
    except CodeRejected as exc:
        raise RuntimeError(f"Rejected: {exc}") from exc


@mcp.tool(
    name="execute_python",
    description="Execute a string of Python code against the live `bpy` module (AST-validated for safety).",
    input_schema={
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python source code to run in Blender.",
            },
        },
        "required": ["code"],
        "additionalProperties": False,
    },
)
def execute_python(code: str) -> dict:
    return run_on_main(_execute_python_impl, code=code)
