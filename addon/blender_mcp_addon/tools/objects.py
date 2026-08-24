"""Object tools: list, get, create, delete, transform."""

from __future__ import annotations

from typing import Any

import bpy

from ..server import mcp, run_on_main

_MESH_PRIMITIVES = {
    "CUBE", "SPHERE", "PLANE", "CYLINDER", "CONE", "TORUS", "MONKEY",
    "CIRCLE", "GRID", "ICOSPHERE", "UVSPHERE",
}

_LIGHT_TYPES = {"POINT", "SUN", "SPOT", "AREA"}
_OBJECT_TYPES = ["MESH", "EMPTY", "CAMERA", "LIGHT"]


# ---------------------------------------------------------------------------
# Sync impls
# ---------------------------------------------------------------------------

def _list_objects_impl(type_filter: str | None = None, limit: int = 200) -> dict:
    objs = bpy.context.scene.objects
    if type_filter:
        objs = [o for o in objs if o.type == type_filter.upper()]
    items = [{"name": o.name, "type": o.type} for o in objs[:limit]]
    return {
        "items": items,
        "count": len(items),
        "total": len(objs),
        "truncated": len(objs) > limit,
    }


def _get_object_impl(name: str) -> dict:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise LookupError(f"Object `{name}` not found.")
    return {
        "name": obj.name,
        "type": obj.type,
        "location": list(obj.location),
        "rotation_euler": list(obj.rotation_euler),
        "scale": list(obj.scale),
        "dimensions": list(obj.dimensions),
        "parent": obj.parent.name if obj.parent else None,
        "children": [c.name for c in obj.children],
        "hide_viewport": obj.hide_viewport,
        "hide_render": obj.hide_render,
        "materials": [m.name for m in obj.data.materials] if hasattr(obj.data, "materials") else [],
        "modifiers": [m.name for m in obj.modifiers],
        "data_name": obj.data.name if obj.data else None,
    }


def _create_object_impl(
    name: str,
    type: str,  # noqa: A002
    primitive: str | None = None,
    light_type: str | None = None,
    location: list[float] | None = None,
    rotation_euler: list[float] | None = None,
    scale: list[float] | None = None,
    assign_material: dict[str, Any] | None = None,
) -> dict:
    obj_type = type.upper()
    if obj_type == "MESH":
        prim = (primitive or "CUBE").upper()
        if prim not in _MESH_PRIMITIVES:
            raise ValueError(f"Unknown primitive: {prim}")
        mesh_ops = {
            "CUBE": bpy.ops.mesh.primitive_cube_add,
            "SPHERE": bpy.ops.mesh.primitive_uv_sphere_add,
            "UVSPHERE": bpy.ops.mesh.primitive_uv_sphere_add,
            "ICOSPHERE": bpy.ops.mesh.primitive_ico_sphere_add,
            "PLANE": bpy.ops.mesh.primitive_plane_add,
            "CYLINDER": bpy.ops.mesh.primitive_cylinder_add,
            "CONE": bpy.ops.mesh.primitive_cone_add,
            "TORUS": bpy.ops.mesh.primitive_torus_add,
            "MONKEY": bpy.ops.mesh.primitive_monkey_add,
            "CIRCLE": bpy.ops.mesh.primitive_circle_add,
            "GRID": bpy.ops.mesh.primitive_grid_add,
        }
        op = mesh_ops[prim]
    elif obj_type == "EMPTY":
        op = bpy.ops.object.empty_add
    elif obj_type == "CAMERA":
        op = bpy.ops.object.camera_add
    elif obj_type == "LIGHT":
        ltype = (light_type or "POINT").upper()
        if ltype not in _LIGHT_TYPES:
            raise ValueError(f"Unknown light_type: {ltype}")
        op = bpy.ops.object.light_add if ltype != "AREA" else bpy.ops.object.area_light_add
        kwargs = _xyz_kwargs("location", location) | _xyz_kwargs("rotation", rotation_euler) | _xyz_kwargs("scale", scale, default=(1, 1, 1))
        kwargs["type"] = ltype
        op(**kwargs)
        obj = bpy.context.view_layer.objects.active
        obj.name = name
        if assign_material:
            _assign_principled(obj, assign_material)
        return {"name": obj.name, "type": obj.type, "location": list(obj.location)}
    else:
        raise ValueError(f"Unsupported type: {obj_type}")

    kwargs = _xyz_kwargs("location", location) | _xyz_kwargs("rotation", rotation_euler) | _xyz_kwargs("scale", scale, default=(1, 1, 1))
    op(**kwargs)
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    if obj_type == "MESH" and assign_material:
        _assign_principled(obj, assign_material)
    return {"name": obj.name, "type": obj.type, "location": list(obj.location)}


def _delete_object_impl(name: str) -> dict:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise LookupError(f"Object `{name}` not found.")
    mesh_data = obj.data
    bpy.data.objects.remove(obj)
    if mesh_data is not None and hasattr(mesh_data, "users") and mesh_data.users == 0:
        try:
            if mesh_data.bl_rna.identifier == "Mesh":
                bpy.data.meshes.remove(mesh_data)
        except (TypeError, AttributeError):
            pass
    return {"deleted": name}


def _transform_object_impl(
    name: str,
    location: list[float] | None = None,
    rotation_euler: list[float] | None = None,
    scale: list[float] | None = None,
) -> dict:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise LookupError(f"Object `{name}` not found.")
    if location is not None:
        obj.location = tuple(location[:3])
    if rotation_euler is not None:
        obj.rotation_euler = tuple(rotation_euler[:3])
    if scale is not None:
        obj.scale = tuple(scale[:3])
    return {
        "name": obj.name,
        "location": list(obj.location),
        "rotation_euler": list(obj.rotation_euler),
        "scale": list(obj.scale),
    }


def _xyz_kwargs(key: str, value: list[float] | None, default: tuple[float, float, float] | None = None) -> dict:
    if value is None:
        return {key: tuple(default)} if default is not None else {}
    return {key: tuple(value[:3])}


def _assign_principled(obj: bpy.types.Object, params: dict[str, Any]) -> None:
    mat = bpy.data.materials.new(name=f"{obj.name}_Material")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        return
    base = params.get("base_color")
    if base and "Base Color" in bsdf.inputs:
        bsdf.inputs["Base Color"].default_value = tuple(base)[:4]
    if "metallic" in params and "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = float(params["metallic"])
    if "roughness" in params and "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = float(params["roughness"])
    if "alpha" in params and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = float(params["alpha"])
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.append(mat)


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="list_objects",
    description="List objects in the active scene, optionally filtered by type.",
    input_schema={
        "type": "object",
        "properties": {
            "type_filter": {
                "type": "string",
                "description": "Optional Blender object type to filter by (e.g. 'MESH', 'LIGHT', 'CAMERA').",
            },
            "limit": {
                "type": "integer",
                "default": 200,
                "description": "Maximum number of objects to return.",
            },
        },
        "additionalProperties": False,
    },
)
def list_objects(type_filter: str | None = None, limit: int = 200) -> dict:
    return run_on_main(_list_objects_impl, type_filter=type_filter, limit=limit)


@mcp.tool(
    name="get_object",
    description="Return the full descriptor of one object: transform, parent, modifiers, materials, dimensions.",
    input_schema={
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "Object name in Blender.",
            },
        },
        "required": ["name"],
        "additionalProperties": False,
    },
)
def get_object(name: str) -> dict:
    return run_on_main(_get_object_impl, name=name)


@mcp.tool(
    name="create_object",
    description="Create a new MESH, EMPTY, CAMERA, or LIGHT in the active scene.",
    input_schema={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Name for the new object."},
            "type": {"type": "string", "enum": _OBJECT_TYPES, "description": "Object type."},
            "primitive": {"type": "string", "description": f"Mesh primitive when type=MESH: {', '.join(sorted(_MESH_PRIMITIVES))}."},
            "light_type": {"type": "string", "description": f"Light type when type=LIGHT: {', '.join(sorted(_LIGHT_TYPES))}."},
            "location": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] location coordinates."},
            "rotation_euler": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] rotation in radians."},
            "scale": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] scale factors."},
            "assign_material": {"type": "object", "description": "Optional Principled BSDF settings (base_color, metallic, roughness, alpha)."},
        },
        "required": ["name", "type"],
        "additionalProperties": False,
    },
)
def create_object(
    name: str,
    type: str,  # noqa: A002
    primitive: str | None = None,
    light_type: str | None = None,
    location: list[float] | None = None,
    rotation_euler: list[float] | None = None,
    scale: list[float] | None = None,
    assign_material: dict[str, Any] | None = None,
) -> dict:
    return run_on_main(
        _create_object_impl,
        name=name,
        type=type,
        primitive=primitive,
        light_type=light_type,
        location=location,
        rotation_euler=rotation_euler,
        scale=scale,
        assign_material=assign_material,
    )


@mcp.tool(
    name="delete_object",
    description="Delete an object by name and clean up orphan mesh data.",
    input_schema={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Name of the object to delete."},
        },
        "required": ["name"],
        "additionalProperties": False,
    },
)
def delete_object(name: str) -> dict:
    return run_on_main(_delete_object_impl, name=name)


@mcp.tool(
    name="transform_object",
    description="Set location, rotation, or scale on an object.",
    input_schema={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Name of the object to transform."},
            "location": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] location coordinates."},
            "rotation_euler": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] rotation in radians."},
            "scale": {"type": "array", "items": {"type": "number"}, "description": "[x, y, z] scale factors."},
        },
        "required": ["name"],
        "additionalProperties": False,
    },
)
def transform_object(
    name: str,
    location: list[float] | None = None,
    rotation_euler: list[float] | None = None,
    scale: list[float] | None = None,
) -> dict:
    return run_on_main(
        _transform_object_impl,
        name=name,
        location=location,
        rotation_euler=rotation_euler,
        scale=scale,
    )
