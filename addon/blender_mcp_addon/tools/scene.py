"""Scene tools: summary, frame control."""

from __future__ import annotations

import bpy

from ..server import mcp, run_on_main


# ---------------------------------------------------------------------------
# Sync impls (run on Blender's main thread via run_on_main)
# ---------------------------------------------------------------------------

def _scene_info_impl() -> dict:
    scene = bpy.context.scene
    objects = [{"name": o.name, "type": o.type} for o in scene.objects]
    by_type: dict[str, int] = {}
    for o in scene.objects:
        by_type[o.type] = by_type.get(o.type, 0) + 1
    return {
        "name": scene.name,
        "frame_current": scene.frame_current,
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "object_count": len(scene.objects),
        "by_type": by_type,
        "render_engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "objects": objects,
    }


def _frame_get_impl() -> dict:
    return {"frame": bpy.context.scene.frame_current}


def _frame_set_impl(frame: int) -> dict:
    bpy.context.scene.frame_set(int(frame))
    return {"frame": bpy.context.scene.frame_current}


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="scene_info",
    description="Return a JSON summary of the active scene: object counts by type, frame range, render engine, resolution, and objects list.",
    input_schema={
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
)
def scene_info() -> dict:
    return run_on_main(_scene_info_impl)


@mcp.tool(
    name="frame_get",
    description="Get the current frame number of the active scene.",
    input_schema={
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
)
def frame_get() -> dict:
    return run_on_main(_frame_get_impl)


@mcp.tool(
    name="frame_set",
    description="Move the timeline to a specific frame number.",
    input_schema={
        "type": "object",
        "properties": {
            "frame": {
                "type": "integer",
                "description": "Frame number to move the timeline to.",
            },
        },
        "required": ["frame"],
        "additionalProperties": False,
    },
)
def frame_set(frame: int) -> dict:
    return run_on_main(_frame_set_impl, frame=frame)
