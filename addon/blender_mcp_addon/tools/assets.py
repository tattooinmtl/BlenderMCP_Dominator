"""Asset tools: import_asset + export_asset."""

from __future__ import annotations

import os
import bpy

from ..server import mcp, run_on_main

# (extension, bpy operator path) pairs.
_IMPORT_TABLE = {
    ".glb":  ("gltf", "bpy.ops.wm.gltf_import"),
    ".gltf": ("gltf", "bpy.ops.wm.gltf_import"),
    ".fbx":  ("fbx",  "bpy.ops.import_scene.fbx"),
    ".obj":  ("obj",  "bpy.ops.wm.obj_import"),
    ".stl":  ("stl",  "bpy.ops.import_mesh.stl"),
    ".ply":  ("ply",  "bpy.ops.import_mesh.ply"),
    ".dae":  ("dae",  "bpy.ops.wm.collada_import"),
    ".usdz": ("usd",  "bpy.ops.wm.usd_import"),
    ".usd":  ("usd",  "bpy.ops.wm.usd_import"),
    ".usda": ("usd",  "bpy.ops.wm.usd_import"),
    ".usdc": ("usd",  "bpy.ops.wm.usd_import"),
    ".x3d":  ("x3d",  "bpy.ops.import_scene.x3d"),
    ".abc":  ("abc",  "bpy.ops.wm.alembic_import"),
}


# (extension, operator path, gltf_format) -- gltf_format only set for gltf/glb.
_EXPORT_TABLE = {
    ".glb":  ("gltf", "bpy.ops.export_scene.gltf", "GLB"),
    ".gltf": ("gltf", "bpy.ops.export_scene.gltf", "GLTF_SEPARATE"),
    ".fbx":  ("fbx",  "bpy.ops.export_scene.fbx",  None),
    ".obj":  ("obj",  "bpy.ops.wm.obj_export",     None),
    ".stl":  ("stl",  "bpy.ops.export_mesh.stl",   None),
    ".ply":  ("ply",  "bpy.ops.export_mesh.ply",   None),
    ".dae":  ("dae",  "bpy.ops.wm.collada_export", None),
    ".usd":  ("usd",  "bpy.ops.wm.usd_export",     None),
    ".usda": ("usd",  "bpy.ops.wm.usd_export",     None),
    ".usdc": ("usd",  "bpy.ops.wm.usd_export",     None),
    ".usdz": ("usd",  "bpy.ops.wm.usd_export",     None),
    ".abc":  ("abc",  "bpy.ops.wm.alembic_export", None),
}


# ---------------------------------------------------------------------------
# Sync impls
# ---------------------------------------------------------------------------

def _resolve_op(path: str):
    obj = bpy
    for part in path.split(".")[1:]:
        obj = getattr(obj, part)
    return obj


def _import_asset_impl(
    file_path: str,
    location: list[float] | None = None,
    scale: list[float] | None = None,
) -> dict:
    target_path = os.path.abspath(file_path)
    if not os.path.isfile(target_path):
        raise FileNotFoundError(f"File not found: {target_path}")
    ext = os.path.splitext(target_path)[1].lower()
    entry = _IMPORT_TABLE.get(ext)
    if entry is None:
        raise ValueError(f"Unsupported extension `{ext}`. Supported: {', '.join(sorted(_IMPORT_TABLE))}.")
    family, op_path = entry
    op = _resolve_op(op_path)

    before = {o.name for o in bpy.data.objects}
    op(filepath=target_path)
    added = sorted(set(bpy.data.objects) - before)
    if not added:
        raise RuntimeError(f"Import completed but no new objects were created (file: {target_path}).")

    if location is not None or scale is not None:
        for obj in added:
            if location is not None and len(location) == 3:
                obj.location = tuple(location)
            if scale is not None and len(scale) == 3:
                obj.scale = tuple(scale)
    return {
        "file_path": target_path,
        "format": family,
        "added_objects": [o.name for o in added],
    }


def _export_asset_impl(
    file_path: str,
    selection_only: bool = False,
    include_skeleton: bool = True,
    include_animations: bool = True,
) -> dict:
    target_path = os.path.abspath(file_path)
    ext = os.path.splitext(target_path)[1].lower()
    entry = _EXPORT_TABLE.get(ext)
    if entry is None:
        raise ValueError(f"Unsupported export extension `{ext}`. Supported: {', '.join(sorted(_EXPORT_TABLE))}.")
    family, op_path, gltf_format = entry
    op = _resolve_op(op_path)
    os.makedirs(os.path.dirname(target_path) or ".", exist_ok=True)

    if family == "gltf":
        op(
            filepath=target_path,
            export_format=gltf_format,
            use_selection=selection_only,
            export_skins=include_skeleton,
            export_bones=include_skeleton,
            export_animations=include_animations,
        )
    elif family == "fbx":
        op(filepath=target_path, use_selection=selection_only, bake_anim=include_animations)
    elif family == "obj":
        op(filepath=target_path, use_selection=selection_only)
    else:
        op(filepath=target_path, use_selection=selection_only)
    return {
        "path": target_path,
        "format": family,
        "selection_only": selection_only,
        "include_skeleton": include_skeleton,
        "include_animations": include_animations,
    }


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="import_asset",
    description="Import a 3D model from disk into the scene (GLB, GLTF, FBX, OBJ, STL, PLY, USD, etc.).",
    input_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Absolute path to the 3D model file."},
            "location": {"type": "array", "items": {"type": "number"}, "description": "Optional [x, y, z] location."},
            "scale": {"type": "array", "items": {"type": "number"}, "description": "Optional [x, y, z] scale."},
        },
        "required": ["file_path"],
        "additionalProperties": False,
    },
)
def import_asset(
    file_path: str,
    location: list[float] | None = None,
    scale: list[float] | None = None,
) -> dict:
    return run_on_main(_import_asset_impl, file_path=file_path, location=location, scale=scale)


@mcp.tool(
    name="export_asset",
    description="Export the current scene (or selected objects) to a 3D file (GLB, GLTF, FBX, OBJ, etc.).",
    input_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "Absolute path of the file to write."},
            "selection_only": {"type": "boolean", "default": False, "description": "Export only selected objects."},
            "include_skeleton": {"type": "boolean", "default": True, "description": "Include armatures/bones."},
            "include_animations": {"type": "boolean", "default": True, "description": "Include animations."},
        },
        "required": ["file_path"],
        "additionalProperties": False,
    },
)
def export_asset(
    file_path: str,
    selection_only: bool = False,
    include_skeleton: bool = True,
    include_animations: bool = True,
) -> dict:
    return run_on_main(
        _export_asset_impl,
        file_path=file_path,
        selection_only=selection_only,
        include_skeleton=include_skeleton,
        include_animations=include_animations,
    )
