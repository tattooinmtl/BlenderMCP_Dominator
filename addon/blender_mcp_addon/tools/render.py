"""Render tools: render_image + screenshot_viewport."""

from __future__ import annotations

import os
import tempfile
import bpy

from ..server import mcp, run_on_main


# ---------------------------------------------------------------------------
# Sync impls
# ---------------------------------------------------------------------------

def _render_image_impl(
    frame: int | None = None,
    output_path: str | None = None,
    format: str = "PNG",  # noqa: A002
) -> dict:
    scene = bpy.context.scene
    fmt = (format or "PNG").upper()
    if fmt not in {"PNG", "OPEN_EXR", "JPEG"}:
        raise ValueError(f"Unsupported format `{fmt}`.")

    if output_path is None:
        tmp = tempfile.NamedTemporaryFile(prefix=f"{scene.name}_", suffix=f".{fmt.lower()}", delete=False)
        tmp.close()
        out_path = tmp.name
    else:
        out_path = output_path
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    if frame is not None:
        scene.frame_set(int(frame))
    scene.render.image_settings.file_format = fmt
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    return {"path": out_path, "format": fmt, "frame": scene.frame_current}


def _screenshot_viewport_impl(output_path: str | None = None) -> dict:
    if output_path is None:
        tmp = tempfile.NamedTemporaryFile(prefix="viewport_", suffix=".png", delete=False)
        tmp.close()
        out_path = tmp.name
    else:
        out_path = output_path
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    area = None
    window = None
    region = None
    wm = getattr(bpy.context, "window_manager", None)
    if wm is not None:
        for win in wm.windows:
            screen = getattr(win, "screen", None)
            if screen is None:
                continue
            for a in screen.areas:
                if a.type == "VIEW_3D":
                    area = a
                    window = win
                    region = next((r for r in a.regions if r.type == "WINDOW"), None)
                    break
            if area is not None:
                break
    if area is None:
        raise RuntimeError("No 3D viewport found in any window.")

    override = {"window": window, "area": area}
    if region is not None:
        override["region"] = region
    with bpy.context.temp_override(**override):
        bpy.ops.screen.screenshot_area(filepath=out_path)
    return {"path": out_path, "format": "PNG"}


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="render_image",
    description="Render the current frame (or a specific frame) to a file.",
    input_schema={
        "type": "object",
        "properties": {
            "frame": {"type": "integer", "description": "Frame to render. Omit for current frame."},
            "output_path": {"type": "string", "description": "Where to write the image. Defaults to a temporary file."},
            "format": {"type": "string", "enum": ["PNG", "OPEN_EXR", "JPEG"], "default": "PNG", "description": "File format."},
        },
        "additionalProperties": False,
    },
)
def render_image(
    frame: int | None = None,
    output_path: str | None = None,
    format: str = "PNG",  # noqa: A002
) -> dict:
    return run_on_main(_render_image_impl, frame=frame, output_path=output_path, format=format)


@mcp.tool(
    name="screenshot_viewport",
    description="Capture the current 3D viewport to a PNG image file.",
    input_schema={
        "type": "object",
        "properties": {
            "output_path": {"type": "string", "description": "Where to write the PNG. Defaults to a temporary file."},
        },
        "additionalProperties": False,
    },
)
def screenshot_viewport(output_path: str | None = None) -> dict:
    return run_on_main(_screenshot_viewport_impl, output_path=output_path)
