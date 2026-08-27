# Tools reference

The Blender add-on exposes the following MCP tools. Every tool:

* Returns `content[].text` (always) and `structuredContent` (when useful).
* Sets MCP annotations (`readOnlyHint`, `destructiveHint`,
  `idempotentHint`, `openWorldHint`).
* Surfaces errors via `isError: true` rather than raising.

## `scene_info`

Read. Returns the active scene summary.

```json
{
  "name": "Scene",
  "frame_current": 1,
  "frame_start": 1,
  "frame_end": 250,
  "object_count": 12,
  "by_type": {"MESH": 9, "LIGHT": 2, "CAMERA": 1},
  "render_engine": "CYCLES",
  "resolution": [1920, 1080],
  "objects": [{"name": "Cube", "type": "MESH"}, ...]
}
```

## `frame_get` / `frame_set`

Read / write the timeline frame.

```
frame_set({ frame: 42 })
```

## `list_objects`

```
list_objects({ type_filter: "MESH", limit: 200 })
```

## `get_object`

```
get_object({ name: "Cube" })
```

## `create_object`

Create any of `MESH`, `EMPTY`, `CAMERA`, `LIGHT`.

```
create_object({
  name: "MySphere",
  type: "MESH",
  primitive: "UVSPHERE",        // CUBE | SPHERE | UVSPHERE | ICOSPHERE |
                                // PLANE | CYLINDER | CONE | TORUS | MONKEY |
                                // CIRCLE | GRID
  location: [0, 0, 1],
  rotation_euler: [0, 0, 0],
  scale: [1, 1, 1],
  assign_material: {
    base_color: [0.9, 0.1, 0.1, 1.0],
    metallic: 0.0,
    roughness: 0.4
  }
})

create_object({
  name: "KeyLight",
  type: "LIGHT",
  light_type: "SUN",            // POINT | SUN | SPOT | AREA
  location: [5, 5, 10]
})
```

## `delete_object`

```
delete_object({ name: "Cube" })
```

## `transform_object`

```
transform_object({
  name: "Cube",
  location: [0, 0, 2],
  rotation_euler: [0, 0, 0.785],
  scale: [1, 1, 1]
})
```

## `set_material`

```
set_material({
  object_name: "Cube",
  name: "Cube_Material",        // optional
  base_color: [0.2, 0.6, 1.0, 1.0],
  metallic: 0.0,
  roughness: 0.3,
  alpha: 1.0,
  ior: 1.45,
  emission_color: [0.0, 0.0, 0.0, 1.0],
  emission_strength: 0.0
})
```

To **reuse** an existing material, pass `existing: "MyMat"`. The tool
will not create a duplicate.

## `set_texture`

Apply an image file as a texture map to a material input.

```
set_texture({
  object_name: "Cube",
  image_path: "C:/assets/wood_albedo.png",
  input: "base_color",          // base_color | metallic | roughness | alpha |
                                // emission | normal | displacement
  material_name: "Cube_Material"  // optional; defaults to obj's first material
})
```

Supported image formats: `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.tga`,
`.bmp`, `.exr`, `.hdr`. For `input: "normal"` a Normal Map node is
inserted between the texture and the BSDF automatically.

## `import_asset`

Import a 3D model from disk. Returns the names of the objects that were
added.

```
import_asset({
  file_path: "C:/assets/character.glb",
  location: [0, 0, 0],          // optional
  scale: [1, 1, 1]              // optional
})
```

Supported extensions: `.glb`, `.gltf`, `.fbx`, `.obj`, `.stl`, `.ply`,
`.dae`, `.usd`, `.usda`, `.usdc`, `.usdz`, `.x3d`, `.abc`.

## `add_modifier`

```
add_modifier({
  object_name: "Cube",
  type: "SUBSURF",              // SUBSURF | MIRROR | SOLIDIFY | ARRAY |
                                // BEVEL | BOOLEAN | SHRINKWRAP | SMOOTH |
                                // DECIMATE | WIREFRAME
  params: { levels: 2, render_levels: 3 }
})
```

For modifier types outside the whitelist, fall back to
`execute_python`.

## `remove_modifier`

```
remove_modifier({ object_name: "Cube", name: "Subdivision" })
// or
remove_modifier({ object_name: "Cube", type: "SUBSURF" })
```

## `render_image`

```
render_image({
  frame: 1,                    // optional, defaults to current
  output_path: "./build/final.png",
  format: "PNG"                // PNG | OPEN_EXR | JPEG
})
```

## `screenshot_viewport`

```
screenshot_viewport({ output_path: "./build/preview.png" })
```

## `execute_python`

```
execute_python({
  code: "bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))"
})
```

The code runs against a curated globals dict (`bpy`, `math`,
whitelisted builtins). Imports of `os`, `sys`, `subprocess`, `shutil`,
`socket`, `urllib`, `http`, `ctypes`, `pickle`, etc. are rejected
up front. Calls to `open`, `system`, `popen`, `remove`, `rmtree`,
`exec`, `eval`, `compile`, `__import__` are also rejected.

This is best-effort, not a sandbox. Don't run truly untrusted code.

## `ping`

```
ping()
```

Returns `{}`. Useful as a connectivity check.

## `get_addon_info`

Read. Returns the capability handshake. Call this first when you connect
to a fresh server.

```json
{
  "name": "Blender MCP",
  "addon_version": [0, 2, 0],
  "protocol_version": 1,
  "min_blender": [5, 2, 0],
  "blender_version": [5, 2, 0],
  "blender_version_string": "5.2.0 LTS",
  "python_version": "3.13.0",
  "capabilities": [
    "add_modifier", "create_object", "delete_object", "execute_python",
    "frame_get", "frame_set", "get_addon_info", "get_object", "import_asset",
    "list_objects", "ping", "remove_modifier", "render_image", "scene_info",
    "screenshot_viewport", "set_material", "set_texture", "transform_object"
  ]
}

# Dominator Tools

## `dominator_health_check`

Full-stack health check.

**Input:** none

**Output:** `{"overall": "ok|degraded|fail", "checks": [...]}`

## `dominator_setup_scene`

Set up a clean Dominator render scene.

**Input:** `{"resolution": 512, "samples": 256, "age": "medieval"}`

**Output:** `{age, resolution, samples, materials}`

## `dominator_build_unit`

Build a procedural unit.

**Input:** `{"unit": "ranged_shooter", "nation": null, "age": "medieval"}`

**Output:** `{unit, age, nation, armature}`

## `dominator_list_units`

List available unit builders.

**Input:** none

**Output:** `{"units": ["ranged_shooter"]}`

## `dominator_build_building`

Build a procedural building.

**Input:** `{"building": "wall", "nation": null, "age": "medieval"}`

**Output:** `{building, age, nation}`

## `dominator_list_buildings`

List available building builders.

**Input:** none

**Output:** `{"buildings": ["wall", "town_center"]}`

## `dominator_apply_nation_palette`

Apply a nation palette to materials.

**Input:** `{"nation": "romans"}`

**Output:** `{nation, materials_updated}`

## `dominator_render_asset`

Render the current scene to a PNG.

**Input:** `{"output_path": "/absolute/path.png"}`

**Output:** `{path, format}`
```
