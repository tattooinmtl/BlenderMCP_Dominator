# Material setup — common recipes

## Glassy translucent

```
set_material({
  object_name: "Bottle",
  name: "Glass",
  base_color: [0.9, 0.95, 1.0, 1.0],
  metallic: 0.0,
  roughness: 0.05,
  alpha: 0.4,
  ior: 1.45,
})
```

> The current add-on sets the material inputs but does not yet toggle
> `Blend Mode` to Alpha Blend. For a true glass effect, follow up with
> `execute_python`:
>
> ```
> import bpy
> obj = bpy.data.objects["Bottle"]
> obj.material_slots[0].material.blend_method = 'BLEND'
> ```

## Emissive panel

```
set_material({
  object_name: "Panel",
  name: "Panel_Emit",
  base_color: [0.0, 0.0, 0.0, 1.0],
  roughness: 1.0,
  emission_color: [0.0, 0.8, 1.0, 1.0],
  emission_strength: 8.0,
})
```

## Brushed metal

```
set_material({
  object_name: "Cog",
  name: "BrushedSteel",
  base_color: [0.7, 0.7, 0.75, 1.0],
  metallic: 1.0,
  roughness: 0.45,
})
```
