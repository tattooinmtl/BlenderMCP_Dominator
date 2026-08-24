"""Material tools: set_material + set_texture."""

from __future__ import annotations

import os
import bpy

from ..server import mcp, run_on_main

_TEXTURE_INPUTS = {
    "base_color": "Base Color",
    "metallic": "Metallic",
    "roughness": "Roughness",
    "alpha": "Alpha",
    "emission": "Emission Color",
    "normal": None,
    "displacement": "Displacement",
}
_TEXTURE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".tga", ".bmp", ".exr", ".hdr"}


# ---------------------------------------------------------------------------
# Sync impls
# ---------------------------------------------------------------------------

def _set_material_impl(
    object_name: str,
    name: str | None = None,
    existing: str | None = None,
    base_color: list[float] | None = None,
    metallic: float | None = None,
    roughness: float | None = None,
    alpha: float | None = None,
    ior: float | None = None,
    emission_color: list[float] | None = None,
    emission_strength: float | None = None,
) -> dict:
    obj = bpy.data.objects.get(object_name)
    if obj is None:
        raise LookupError(f"Object `{object_name}` not found.")
    if not hasattr(obj.data, "materials"):
        raise TypeError(f"Object `{object_name}` cannot hold materials.")

    if existing:
        material = bpy.data.materials.get(existing)
        if material is None:
            raise LookupError(f"Material `{existing}` not found.")
    else:
        material_name = name or f"{obj.name}_Material"
        material = bpy.data.materials.get(material_name) or bpy.data.materials.new(name=material_name)

    material.use_nodes = True
    nt = material.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    inputs = bsdf.inputs
    if base_color is not None and "Base Color" in inputs:
        inputs["Base Color"].default_value = _rgba(base_color)
    if metallic is not None and "Metallic" in inputs:
        inputs["Metallic"].default_value = float(metallic)
    if roughness is not None and "Roughness" in inputs:
        inputs["Roughness"].default_value = float(roughness)
    if alpha is not None and "Alpha" in inputs:
        inputs["Alpha"].default_value = float(alpha)
    if ior is not None and "IOR" in inputs:
        inputs["IOR"].default_value = float(ior)
    if emission_color is not None and "Emission Color" in inputs:
        inputs["Emission Color"].default_value = _rgba(emission_color)
    if emission_strength is not None and "Emission Strength" in inputs:
        inputs["Emission Strength"].default_value = float(emission_strength)

    if not obj.data.materials:
        obj.data.materials.append(material)
    else:
        obj.data.materials[0] = material

    return {"object": obj.name, "material": material.name}


def _set_texture_impl(
    object_name: str,
    image_path: str,
    input: str,  # noqa: A002
    material_name: str | None = None,
) -> dict:
    obj = bpy.data.objects.get(object_name)
    if obj is None:
        raise LookupError(f"Object `{object_name}` not found.")
    if not hasattr(obj.data, "materials"):
        raise TypeError(f"Object `{object_name}` cannot hold materials.")

    img_path = os.path.abspath(image_path)
    if not os.path.isfile(img_path):
        raise FileNotFoundError(f"Image not found: {img_path}")
    ext = os.path.splitext(img_path)[1].lower()
    if ext not in _TEXTURE_EXTS:
        raise ValueError(f"Unsupported image extension `{ext}`. Supported: {', '.join(sorted(_TEXTURE_EXTS))}.")
    if input not in _TEXTURE_INPUTS:
        raise ValueError(f"Unsupported input `{input}`. Choose one of: {', '.join(_TEXTURE_INPUTS)}.")

    material = bpy.data.materials.get(material_name) if material_name else None
    if material is None:
        if not obj.data.materials:
            material = bpy.data.materials.new(name=f"{obj.name}_Material")
            obj.data.materials.append(material)
        else:
            material = obj.data.materials[0]

    material.use_nodes = True
    nt = material.node_tree
    bsdf = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    image = bpy.data.images.get(os.path.basename(img_path))
    if image is None or os.path.abspath(bpy.path.abspath(image.filepath)) != img_path:
        image = bpy.data.images.load(img_path)

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = image
    tex_node.location = (bsdf.location.x - 300, bsdf.location.y)

    if input == "normal":
        normal_node = nt.nodes.new("ShaderNodeNormalMap")
        normal_node.location = (bsdf.location.x - 150, bsdf.location.y)
        nt.links.new(tex_node.outputs["Color"], normal_node.inputs["Color"])
        if "Normal" in bsdf.inputs:
            nt.links.new(normal_node.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        sink = _TEXTURE_INPUTS[input]
        if sink and sink in bsdf.inputs:
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs[sink])

    return {"object": obj.name, "material": material.name, "input": input, "image": image.name}


def _rgba(values: list[float]) -> tuple[float, float, float, float]:
    r, g, b = values[:3]
    a = values[3] if len(values) >= 4 else 1.0
    return (float(r), float(g), float(b), float(a))


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

@mcp.tool(
    name="set_material",
    description="Create a new material (or reuse existing) and configure its Principled BSDF inputs on an object.",
    input_schema={
        "type": "object",
        "properties": {
            "object_name": {"type": "string", "description": "Target object name."},
            "name": {"type": "string", "description": "Material name (default: <Object>_Material)."},
            "existing": {"type": "string", "description": "If set, reuse this existing material."},
            "base_color": {"type": "array", "items": {"type": "number"}, "description": "RGBA values (0..1)."},
            "metallic": {"type": "number", "minimum": 0, "maximum": 1},
            "roughness": {"type": "number", "minimum": 0, "maximum": 1},
            "alpha": {"type": "number", "minimum": 0, "maximum": 1},
            "ior": {"type": "number", "minimum": 0, "maximum": 5},
            "emission_color": {"type": "array", "items": {"type": "number"}, "description": "RGBA for emission."},
            "emission_strength": {"type": "number", "minimum": 0},
        },
        "required": ["object_name"],
        "additionalProperties": False,
    },
)
def set_material(
    object_name: str,
    name: str | None = None,
    existing: str | None = None,
    base_color: list[float] | None = None,
    metallic: float | None = None,
    roughness: float | None = None,
    alpha: float | None = None,
    ior: float | None = None,
    emission_color: list[float] | None = None,
    emission_strength: float | None = None,
) -> dict:
    return run_on_main(
        _set_material_impl,
        object_name=object_name,
        name=name,
        existing=existing,
        base_color=base_color,
        metallic=metallic,
        roughness=roughness,
        alpha=alpha,
        ior=ior,
        emission_color=emission_color,
        emission_strength=emission_strength,
    )


@mcp.tool(
    name="set_texture",
    description="Apply an image file as a texture map to a material's Principled BSDF input.",
    input_schema={
        "type": "object",
        "properties": {
            "object_name": {"type": "string", "description": "Target object name."},
            "image_path": {"type": "string", "description": "Absolute path to the image file."},
            "input": {"type": "string", "enum": list(_TEXTURE_INPUTS.keys()), "description": "Which BSDF input to drive."},
            "material_name": {"type": "string", "description": "Optional material name to apply to."},
        },
        "required": ["object_name", "image_path", "input"],
        "additionalProperties": False,
    },
)
def set_texture(
    object_name: str,
    image_path: str,
    input: str,  # noqa: A002
    material_name: str | None = None,
) -> dict:
    return run_on_main(
        _set_texture_impl,
        object_name=object_name,
        image_path=image_path,
        input=input,
        material_name=material_name,
    )
