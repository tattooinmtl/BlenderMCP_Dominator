# Render workflow — getting an image out of Blender

## Fast visual check

`screenshot_viewport` is cheaper than `render_image` because it skips
the full Cycles/Eevee evaluation. Use it during iteration:

```
screenshot_viewport({ output_path: "./build/preview.png" })
```

## Final render

When you're happy with the preview, do a full render:

```
render_image({
  frame: 1,
  output_path: "./build/final.png",
  format: "PNG",
})
```

## Multi-frame batch

For an animation, ask the agent to loop. The agent should:

1. Set `scene.frame_start` and `scene.frame_end`.
2. For each frame in `[start..end]`, call `render_image({ frame: N, ... })`.

Or — more efficient — set the output to a path with a `#` placeholder
(e.g. `./build/frame_####.png`) and call `execute_python` once with
`bpy.ops.render.render(animation=True)`. The agent can choose whichever
fits the situation.
