"""bpy helpers — JSON-safe serialization of Blender data blocks.

Blender's data model has cyclic references (Object <-> Mesh, etc.) and
custom types that don't survive `json.dumps`. These helpers flatten the
parts we expose to MCP clients into plain dicts / lists / strings.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

# `bpy` and `mathutils` are provided by Blender at runtime. Importing them
# at module load would break the add-on's unit tests in a plain Python
# environment, so they're resolved lazily.
try:
    import bpy  # type: ignore[import-not-found]
    _HAS_BPY = True
except ImportError:  # pragma: no cover - Blender always provides this
    bpy = None  # type: ignore[assignment]
    _HAS_BPY = False

try:
    from mathutils import Matrix, Vector  # type: ignore[import-not-found]
    _HAS_MATHUTILS = True
except ImportError:  # pragma: no cover - Blender always provides this
    Matrix = None  # type: ignore[assignment]
    Vector = None  # type: ignore[assignment]
    _HAS_MATHUTILS = False


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def json_safe(value: Any) -> Any:
    """Recursively convert a value into something `json.dumps` can handle."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if _HAS_MATHUTILS and isinstance(value, (Vector, tuple, list)):
        return [json_safe(v) for v in value]
    if _HAS_MATHUTILS and isinstance(value, Matrix):
        return [json_safe(row) for row in value]
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    # Fall back to a string representation; never raise.
    return str(value)


def resolve_object(name: str) -> bpy.types.Object | None:
    """Look up an object by name; returns None if not found."""
    return bpy.data.objects.get(name)


def active_scene() -> bpy.types.Scene:
    return bpy.context.scene


# ---------------------------------------------------------------------------
# Object descriptor
# ---------------------------------------------------------------------------

def describe_object(obj: bpy.types.Object) -> dict[str, Any]:
    """Return a JSON-safe summary of an object."""
    return {
        "name": obj.name,
        "type": obj.type,
        "location": json_safe(obj.location),
        "rotation_euler": json_safe(obj.rotation_euler),
        "scale": json_safe(obj.scale),
        "dimensions": json_safe(obj.dimensions),
        "parent": obj.parent.name if obj.parent else None,
        "children": [c.name for c in obj.children],
        "hide_viewport": obj.hide_viewport,
        "hide_render": obj.hide_render,
        "materials": [m.name for m in obj.data.materials] if hasattr(obj.data, "materials") else [],
        "modifiers": [m.name for m in obj.modifiers],
        "data_name": obj.data.name if obj.data else None,
    }


# ---------------------------------------------------------------------------
# Scene summary
# ---------------------------------------------------------------------------

def describe_scene(scene: bpy.types.Scene | None = None) -> dict[str, Any]:
    scene = scene or active_scene()
    objects: list[dict[str, Any]] = []
    by_type: dict[str, int] = {}
    for obj in scene.objects:
        by_type[obj.type] = by_type.get(obj.type, 0) + 1
        objects.append({"name": obj.name, "type": obj.type})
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


# ---------------------------------------------------------------------------
# Material descriptor
# ---------------------------------------------------------------------------

def describe_material(material: bpy.types.Material) -> dict[str, Any]:
    info: dict[str, Any] = {
        "name": material.name,
        "use_nodes": material.use_nodes,
    }
    if material.use_nodes and material.node_tree:
        principled = _find_principled_bsdf(material.node_tree)
        if principled is not None:
            inputs = principled.inputs
            sample: dict[str, Any] = {}
            for name in ("Base Color", "Metallic", "Roughness", "Alpha", "IOR"):
                if name in inputs:
                    sample[name] = json_safe(inputs[name].default_value)
            info["principled"] = sample
    return info


def _find_principled_bsdf(node_tree: bpy.types.NodeTree):
    for node in node_tree.nodes:
        if node.bl_idname == "ShaderNodeBsdfPrincipled":
            return node
    return None
