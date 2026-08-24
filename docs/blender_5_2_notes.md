# Blender 5.2 LTS — bpy notes that matter for this add-on

The add-on targets Blender 5.2.0 LTS (released 2026-07-14, maintained
through 2028-07). A few API points to watch out for:

## Python 3.13

Blender 5.1 bumped to Python 3.13 (VFX platform 2026). 5.2 carries that
forward. The add-on uses no 3.13-only syntax, so it should also load on
Blender 4.x LTS builds with Python 3.11.

## Geometry Nodes modifier → RNA

> Geometry Nodes modifier access changed. Modifiers now expose proper
> RNA properties rather than relying on custom property string keys.

We don't currently read or write Geometry Nodes modifier parameters. If
you need to, prefer `mod.identifier` (stable) over `mod.name` (mutable)
when scripting.

## Compare / Random Value socket identifiers

The `Compare` and `Random Value` nodes changed their socket identifiers.
Anything that builds Geometry Node trees via Python should re-pin sockets
by their new identifier.

## `bpy.data.all_ids`

A flat iterator over every data block. Useful for "show me everything in
the file" summaries — cheaper than walking each collection.

## `bpy.app.handler.exit_pre`

New handler that fires before Blender exits. Could be used to flush a
write-ahead log, but the add-on does not currently rely on it.

## `paint.eraser_brush` removed

If you script the sculpt/paint tools, the eraser brush moved to
`paint.eraser_brush_asset_reference` (or use the `Paint` unified API).

## `MeshAutomaskingSettings`

Sculpt auto-mask settings moved to a dedicated struct available on `Paint`
and `Brush`. Use the new path when reading/writing auto-mask config.

## ID-property nesting cap = 1024

Deeply nested custom properties will now raise on assignment rather than
segfaulting. The add-on's `set_material` writes a flat dict, so we are
not at risk, but callers using `execute_python` should keep this in
mind.

## Image buffer protocol

`bpy.types.Image` now supports the Python buffer protocol for direct
pixel access. This is a faster path for tools that want to do per-pixel
inspection; not used by the add-on today.
