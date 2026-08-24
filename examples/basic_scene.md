# Basic scene — agent recipe

Goal: end-to-end walkthrough of the most common operations.

## 1. Start the server

In Blender, enable the **Blender MCP** add-on and click **Start Server** in
its preferences. The status line should read:

```
MCP server listening on http://127.0.0.1:8765/mcp
```

## 2. Ask the agent

In a MiniMax Code chat:

> Use the blender connector. First call `scene_info` and tell me what's
> already in the scene. Then build a quick still life: a red metallic
> sphere on a glossy black plane, with a single sun light. Finally render
> frame 1 to `./build/still_life.png`.

The agent should:

1. `tools/call` `scene_info` (read).
2. `tools/call` `create_object` (plane) at `(0, 0, 0)`.
3. `tools/call` `set_material` (plane → black, roughness 0.2, metallic 0.0).
4. `tools/call` `create_object` (sphere) at `(0, 0, 1)`.
5. `tools/call` `set_material` (sphere → red, roughness 0.3, metallic 0.8).
6. `tools/call` `create_object` (light, type=SUN) at `(5, 5, 10)`.
7. `tools/call` `render_image` (frame 1, output_path=./build/still_life.png).

## 3. Verify

The agent should report a `structuredContent.path` of `./build/still_life.png`.
Open it to confirm.
