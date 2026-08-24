"""Modifier tools: add + remove."""

from __future__ import annotations

from typing import Any

import bpy

from ..server import mcp, run_on_main

_SUPPORTED = {
    "SUBSURF": {"params": ("levels", "render_levels")},
    "MIRROR": {"params": ("use_axis", "use_bisect", "use_mirror_merge", "merge_threshold")},
    "SOLIDIFY": {"params": ("thickness", "offset")},
    "ARRAY": {"params": ("count", "use_relative_offset", "use_object_offset")},
    "BEVEL": {"params": ("width", "segments", "profile")},
    "BOOLEAN": {"params": ("operation", "object")},
    "SHRINKWRAP": {"params": ("wrap_method", "target", "offset")},
    "SMOOTH": {"params": ("factor", "iterations")},
    "DECIMATE": {"params": ("ratio", "decimate_type")},
    "WIREFRAME": {"params": ("thickness", "use_replace", "use_even_offset")},
}


# ---------------------------------------------------------------------------
# Sync impls
# ---------------------------------------------------------------------------

def _add_modifier_impl(
    object_name: str,
    type: str,  # noqa: A002
    name: str | None = None,
    params: dict[str, Any] | None = None,
) -> dict:
    mod_type = type.upper()
    if mod_type not in _SUPPORTED:
        raise ValueError(f"Unsupported modifier type `{mod_type}`. Use execute_python for others.")
    obj = bpy.data.objects.get(object_name)
    if obj is None or obj.type != "MESH":
        raise LookupError(f"Object `{object_name}` not found or not a mesh.")
    mod = obj.modifiers.new(name=name or mod_type, type=mod_type)
    if params:
        for key, value in params.items():
            if not hasattr(mod, key):
                raise AttributeError(f"Modifier {mod_type} has no property `{key}`.")
            setattr(mod, key, value)
    return {"name": mod.name, "type": mod.type}


def _remove_modifier_impl(
    object_name: str,
    name: str | None = None,
    type: str | None = None,  # noqa: A002
) -> dict:
    obj = bpy.data.objects.get(object_name)
    if obj is None:
        raise LookupError(f"Object `{object_name}` not found.")
    target_name: str | None = None
    if name:
        for m in obj.modifiers:
            if m.name == name:
                target_name = m.name
                break
        if target_name is None:
            raise LookupError(f"Modifier `{name}` not found on `{object_name}`.")
    elif type:
        candidates = [m for m in obj.modifiers if m.type == type.upper()]
        if not candidates:
            raise LookupError(f"No `{type}` modifier on `{object_name}`.")
        if len(candidates) > 1:
            raise ValueError(f"Multiple `{type}` modifiers; pass `name` to disambiguate.")
        target_name = candidates[0].name
    else:
        raise ValueError("Pass either `name` or `type` to identify the modifier.")

    with bpy.context.temp_override(active_object=obj, object=obj):
        bpy.ops.object.modifier_remove(modifier=target_name)
    return {"removed": target_name}


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="add_modifier",
    description="Add a modifier to a mesh object (SUBSURF, MIRROR, SOLIDIFY, ARRAY, BEVEL, BOOLEAN, etc.).",
    input_schema={
        "type": "object",
        "properties": {
            "object_name": {"type": "string", "description": "Target mesh object name."},
            "type": {"type": "string", "enum": list(_SUPPORTED.keys()), "description": "Modifier type."},
            "name": {"type": "string", "description": "Optional custom name for the modifier."},
            "params": {"type": "object", "description": "Optional modifier-specific properties."},
        },
        "required": ["object_name", "type"],
        "additionalProperties": False,
    },
)
def add_modifier(
    object_name: str,
    type: str,  # noqa: A002
    name: str | None = None,
    params: dict[str, Any] | None = None,
) -> dict:
    return run_on_main(_add_modifier_impl, object_name=object_name, type=type, name=name, params=params)


@mcp.tool(
    name="remove_modifier",
    description="Remove a modifier from a mesh object by name or type.",
    input_schema={
        "type": "object",
        "properties": {
            "object_name": {"type": "string", "description": "Target mesh object name."},
            "name": {"type": "string", "description": "Modifier name to remove."},
            "type": {"type": "string", "description": "Modifier type to remove (if name is omitted)."},
        },
        "required": ["object_name"],
        "additionalProperties": False,
    },
)
def remove_modifier(
    object_name: str,
    name: str | None = None,
    type: str | None = None,  # noqa: A002
) -> dict:
    return run_on_main(_remove_modifier_impl, object_name=object_name, name=name, type=type)
