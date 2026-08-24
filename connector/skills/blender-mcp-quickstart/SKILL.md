---
name: blender-mcp-quickstart
description: Quick-start guide for the blender-mcp MiniMax plugin. Read this first when the user asks you to drive Blender through the blender MCP server. Triggers on any request that mentions Blender, the blender connector, the blender MCP server, bpy, .blend files, or 3D scene operations. Lists the available tools, the recommended first call, and the safety rules for execute_python.
---

# Blender MCP — quick-start for the agent

You are driving **Blender 5.2 LTS** through the local MCP server bundled with
this plugin. The server runs *inside* Blender itself (the add-on starts a
local HTTP listener on `127.0.0.1:8765`), so all operations happen against
the user's live session — there is no separate Blender process for you to
spawn.

## First call: capability handshake

Before doing anything else, call **`get_addon_info`**. It returns:

* the add-on's SemVer
* the protocol version it speaks
* the Blender version (string + tuple)
* a sorted list of every tool the server exposes
* the bundled Python version

If a tool you want isn't in the `capabilities` list, fall back to
`execute_python` — but prefer the dedicated tool when available.

## Tool index (in order of usefulness)

| Tool | When to use it |
| --- | --- |
| `scene_info` | First read of any new session — frame, render engine, object counts, full object list. |
| `list_objects` | Same as `scene_info` but filtered by type, with pagination. |
| `get_object` | Full descriptor (transform, modifiers, materials, children). |
| `create_object` | Build a mesh/empty/camera/light with optional initial transform + material. |
| `delete_object` | Remove by name. |
| `transform_object` | Set location/rotation/scale. Any field can be omitted. |
| `set_material` | Principled BSDF on a material. Reuse via `existing`. |
| `set_texture` | Apply an image file to a material input (base_color, roughness, normal, etc.). |
| `add_modifier` | Whitelist: SUBSURF, MIRROR, SOLIDIFY, ARRAY, BEVEL, BOOLEAN, SHRINKWRAP, SMOOTH, DECIMATE, WIREFRAME. |
| `remove_modifier` | By name or by type. |
| `import_asset` | GLB / GLTF / FBX / OBJ / STL / PLY / DAE / USD / X3D / ABC. |
| `frame_get` / `frame_set` | Timeline control. |
| `render_image` | Full Cycles/Eevee render to a file. Slow. |
| `screenshot_viewport` | Quick PNG of the 3D viewport. Cheap — use for iteration. |
| `execute_python` | Anything the above can't do. AST-validated, with dangerous imports blocked. |
| `ping` | Connectivity check. |
| `get_addon_info` | Always call first. |

## Safety rules

1. **Read before write.** When the scene state is unknown, call `scene_info`
   or `list_objects` first so you don't trample existing objects.
2. **Prefer named tools over `execute_python`.** Each dedicated tool has
   validation; raw code does not. Only fall through to `execute_python`
   when the dedicated tool doesn't support what you need (e.g. a modifier
   outside the whitelist, or a Physics setup).
3. **`execute_python` is sandboxed but not airtight.** Imports of `os`,
   `sys`, `subprocess`, `shutil`, `socket`, `urllib`, `http`, `ctypes`,
   `pickle`, etc. are rejected up front. Calls to `open`, `system`,
   `popen`, `remove`, `rmtree`, `exec`, `eval`, `compile`, `__import__`
   are also rejected. The code runs with a curated `__builtins__` — no
   `__import__`, no `breakpoint`.
4. **Render = slow.** Default `screenshot_viewport` for iteration. Only
   switch to `render_image` when the user explicitly asks for a final.
5. **Bigger scenes need paging.** `list_objects` defaults to 200 items;
   raise the `limit` if the scene has more. `scene_info` always returns
   the full list (small fields only) — fine up to a few hundred objects.

## When a tool is missing or fails

If a tool call returns `isError: true`:

* Read the message — it usually says exactly what's wrong (unknown
  modifier, missing object, file not found, ...).
* For "Unknown tool" or "method not found", the running add-on is older
  than this Skill expects. Fall back to `execute_python` for the
  missing operation, and mention the version mismatch to the user.
* For "Tool X failed: <python exception>", surface the exception
  message verbatim to the user. Do not retry the same call — fix the
  arguments first.

## Common recipes

**Quick still life with PBR materials**

```
scene_info                              # understand what's there
create_object({name:"Plane",type:"MESH",primitive:"PLANE",scale:[3,3,1]})
set_material({object_name:"Plane",base_color:[0.05,0.05,0.05,1],metallic:0,roughness:0.4})
create_object({name:"Sphere",type:"MESH",primitive:"UVSPHERE",location:[0,0,1]})
set_material({object_name:"Sphere",base_color:[0.9,0.1,0.1,1],metallic:0.6,roughness:0.25})
create_object({name:"KeyLight",type:"LIGHT",light_type:"SUN",location:[4,4,8]})
screenshot_viewport({output_path:"./build/preview.png"})
```

**Apply a downloaded texture pack**

```
import_asset({file_path:"C:/assets/character.glb"})
set_material({object_name:"character",name:"Skin"})
set_texture({object_name:"character",image_path:"C:/assets/skin_albedo.png",input:"base_color"})
set_texture({object_name:"character",image_path:"C:/assets/skin_normal.png",input:"normal"})
set_texture({object_name:"character",image_path:"C:/assets/skin_roughness.png",input:"roughness"})
```

**Iterate a material until it looks right**

```
screenshot_viewport({output_path:"./tmp/p1.png"})
set_material({object_name:"Cube",roughness:0.1,metallic:0.9})
screenshot_viewport({output_path:"./tmp/p2.png"})
# compare visually, adjust again
```

**Final render**

```
render_image({frame:1,output_path:"./build/final.png",format:"PNG"})
```
