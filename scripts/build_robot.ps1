# Build a cute cartoon robot with a skeleton armature and export to GLB.
#
# Sequence:
#   1. Wipe the scene to a known starting point.
#   2. Build the body using first-class tools (create_object, set_material,
#      transform_object, add_modifier) so the agent -- and you -- can see
#      each tool fire.
#   3. One execute_python call for the materials (assigning 18 materials
#      one tool call at a time would be noise).
#   4. One execute_python call for the armature + bone binding (all
#      interrelated).
#   5. Screenshot the viewport.
#   6. Export to GLB with skeleton + bones enabled.
#
# Usage:
#   pwsh ./scripts/build_robot.ps1
#   pwsh ./scripts/build_robot.ps1 -OutDir 'C:\some\other\dir'
[CmdletBinding()]
param(
    [string]$McpHost = "127.0.0.1",
    [int]$McpPort = 8765,
    [string]$OutDir = "C:/blender_addon_mcp/build"
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true

$base = "http://$($McpHost):$($McpPort)/mcp"
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$script:nextId = 0
function New-Id { $script:nextId += 1; return $script:nextId }

# Generic call: any tool, any args hashtable. Pass a hashtable via $Arguments.
function Call-McpTool {
    param(
        [Parameter(Mandatory)] [string] $Tool,
        [hashtable] $Arguments = @{}
    )
    $payload = @{
        jsonrpc  = "2.0"
        id       = (New-Id)
        method   = "tools/call"
        params   = @{
            name      = $Tool
            arguments = $Arguments
        }
    }
    $body = $payload | ConvertTo-Json -Depth 12 -Compress
    $r = Invoke-WebRequest -Uri $base -Method POST -ContentType 'application/json' -Body $body -UseBasicParsing -TimeoutSec 30
    $json = $r.Content | ConvertFrom-Json
    if ($json.result.PSObject.Properties.Name -contains 'isError' -and $json.result.isError) {
        Write-Host "    [SERVER] $($json.result.content[0].text)" -ForegroundColor Red
        throw "tool $Tool failed: $($json.result.content[0].text)"
    }
    $line = $json.result.content[0].text
    if ($line.Length -gt 120) { $line = $line.Substring(0, 120) + "..." }
    return $line
}

# ---------------------------------------------------------------------------
# 1. Wipe the scene
# ---------------------------------------------------------------------------
Write-Host "==> Wiping scene to a clean state"
$null = Call-McpTool -Tool "execute_python" -Arguments @{
    code = @'
import bpy
bpy.ops.object.select_all(action='DESELECT')
for o in list(bpy.data.objects):
    if o.type not in {'CAMERA', 'LIGHT'}:
        o.select_set(True)
bpy.ops.object.delete()
'@
}

# ---------------------------------------------------------------------------
# 2. Body parts (using create_object + add_modifier)
# ---------------------------------------------------------------------------
Write-Host "==> Head (white sphere)"
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_Head"
    type = "MESH"
    primitive = "UVSPHERE"
    location = @(0, 0, 2.4)
    scale = @(0.75, 0.75, 0.75)
}

Write-Host "==> Body (cyan rounded cube)"
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_Body"
    type = "MESH"
    primitive = "CUBE"
    location = @(0, 0, 1.1)
    scale = @(1.2, 0.85, 1.4)
}
$null = Call-McpTool -Tool "add_modifier" -Arguments @{
    object_name = "Bot_Body"
    type = "BEVEL"
    params = @{ width = 0.08; segments = 4 }
}

Write-Host "==> Antenna (pole + bulb)"
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_Antenna"
    type = "MESH"
    primitive = "CYLINDER"
    location = @(0, -0.18, 3.05)
    scale = @(0.05, 0.05, 0.25)
}
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_AntennaBulb"
    type = "MESH"
    primitive = "UVSPHERE"
    location = @(0, -0.18, 3.35)
    scale = @(0.12, 0.12, 0.12)
}

Write-Host "==> Eyes + mouth"
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_EyeL"
    type = "MESH"
    primitive = "UVSPHERE"
    location = @(-0.22, -0.62, 2.45)
    scale = @(0.1, 0.1, 0.1)
}
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_EyeR"
    type = "MESH"
    primitive = "UVSPHERE"
    location = @(0.22, -0.62, 2.45)
    scale = @(0.1, 0.1, 0.1)
}
$null = Call-McpTool -Tool "create_object" -Arguments @{
    name = "Bot_Mouth"
    type = "MESH"
    primitive = "CUBE"
    location = @(0, -0.7, 2.2)
    scale = @(0.25, 0.04, 0.08)
}
$null = Call-McpTool -Tool "add_modifier" -Arguments @{
    object_name = "Bot_Mouth"
    type = "BEVEL"
    params = @{ width = 0.02; segments = 3 }
}

Write-Host "==> Arms (both sides)"
foreach ($side in @(-1, 1)) {
    $abs = [math]::Abs($side)
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_ArmUpper_$abs"
        type = "MESH"
        primitive = "CYLINDER"
        location = @($side * 0.9, 0, 1.55)
        scale = @(0.13, 0.13, 0.55)
    }
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_ArmLower_$abs"
        type = "MESH"
        primitive = "CYLINDER"
        location = @($side * 1.15, 0, 0.75)
        scale = @(0.12, 0.12, 0.5)
    }
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_Hand_$abs"
        type = "MESH"
        primitive = "UVSPHERE"
        location = @($side * 1.4, 0, 0.25)
        scale = @(0.18, 0.18, 0.18)
    }
}

Write-Host "==> Legs (both sides)"
foreach ($side in @(-1, 1)) {
    $abs = [math]::Abs($side)
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_LegUpper_$abs"
        type = "MESH"
        primitive = "CYLINDER"
        location = @($side * 0.32, 0, 0.05)
        scale = @(0.16, 0.16, 0.5)
    }
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_LegLower_$abs"
        type = "MESH"
        primitive = "CYLINDER"
        location = @($side * 0.32, 0, -0.55)
        scale = @(0.14, 0.14, 0.45)
    }
    $null = Call-McpTool -Tool "create_object" -Arguments @{
        name = "Bot_Foot_$abs"
        type = "MESH"
        primitive = "UVSPHERE"
        location = @($side * 0.32, 0.2, -1.1)
        scale = @(0.18, 0.28, 0.12)
    }
}

# ---------------------------------------------------------------------------
# 3. Materials -- one execute_python; 18 per-object calls would be noise.
# ---------------------------------------------------------------------------
Write-Host "==> Materials"
$null = Call-McpTool -Tool "execute_python" -Arguments @{
    code = @'
import bpy

def principled(name, base, metallic=0.0, roughness=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return m

WHITE = (0.92, 0.93, 0.95, 1.0)
CYAN  = (0.20, 0.75, 0.90, 1.0)
DARK  = (0.10, 0.10, 0.12, 1.0)
GREY  = (0.55, 0.57, 0.62, 1.0)
DGREY = (0.30, 0.32, 0.36, 1.0)
RED   = (0.95, 0.20, 0.25, 1.0)

specs = [
    ("Bot_Head",        WHITE, 0.15, 0.35),
    ("Bot_Body",        CYAN,  0.40, 0.30),
    ("Bot_Antenna",     GREY,  0.70, 0.40),
    ("Bot_AntennaBulb", RED,   0.20, 0.25),
    ("Bot_EyeL",        DARK,  0.00, 0.05),
    ("Bot_EyeR",        DARK,  0.00, 0.05),
    ("Bot_Mouth",       DARK,  0.00, 0.30),
]
for s in (-1, 1):
    a = abs(s)
    specs += [
        (f"Bot_ArmUpper_{a}", GREY,  0.50, 0.45),
        (f"Bot_ArmLower_{a}", GREY,  0.50, 0.45),
        (f"Bot_Hand_{a}",     DGREY, 0.60, 0.40),
        (f"Bot_LegUpper_{a}", DGREY, 0.55, 0.45),
        (f"Bot_LegLower_{a}", DGREY, 0.55, 0.45),
        (f"Bot_Foot_{a}",     DGREY, 0.40, 0.50),
    ]

for name, color, met, rough in specs:
    obj = bpy.data.objects.get(name)
    if obj is None:
        continue
    mat = principled(name + "_Mat", color, met, rough)
    if not obj.data.materials:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat
'@
}

# ---------------------------------------------------------------------------
# 4. Armature + bone binding (all in one execute_python -- the rig is
#    interrelated and the per-bone parenting needs to happen with the
#    armature in a specific state).
# ---------------------------------------------------------------------------
Write-Host "==> Armature + bone binding"
$null = Call-McpTool -Tool "execute_python" -Arguments @{
    code = @'
import bpy

bpy.ops.object.armature_add(enter_editmode=False, location=(0, 0, 0))
arm = bpy.context.view_layer.objects.active
arm.name = "Bot_Armature"
arm.show_in_front = True

bpy.ops.object.mode_set(mode='EDIT')
ebs = arm.data.edit_bones
for b in list(ebs):
    ebs.remove(b)

def add(name, head, tail, parent=None):
    b = ebs.new(name)
    b.head = head
    b.tail = tail
    if parent is not None:
        b.parent = ebs[parent]
        b.use_connect = False
    return b

# Spine
add("Root",  (0, 0, 0.0),  (0, 0, 0.5))
add("Spine", (0, 0, 0.5),  (0, 0, 1.6),  parent="Root")
add("Neck",  (0, 0, 1.6),  (0, 0, 2.15), parent="Spine")
add("Head",  (0, 0, 2.15), (0, 0, 2.75), parent="Neck")

# Arms
for s in (-1, 1):
    sx = s * 0.7
    add(f"L_Shoulder_{s}", (sx, 0, 1.85), (sx, 0, 1.55), parent="Spine")
    add(f"L_UpperArm_{s}", (sx, 0, 1.55), (sx, 0, 0.95), parent=f"L_Shoulder_{s}")
    add(f"L_Forearm_{s}",  (sx, 0, 0.95), (sx * 1.15, 0, 0.45), parent=f"L_UpperArm_{s}")
    add(f"L_Hand_{s}",     (sx * 1.15, 0, 0.45), (sx * 1.4, 0, 0.15), parent=f"L_Forearm_{s}")

# Legs
for s in (-1, 1):
    sx = s * 0.32
    add(f"L_Hip_{s}",      (sx, 0, 0.5),  (sx, 0, 0.05), parent="Root")
    add(f"L_UpperLeg_{s}", (sx, 0, 0.05), (sx, 0, -0.5), parent=f"L_Hip_{s}")
    add(f"L_LowerLeg_{s}", (sx, 0, -0.5), (sx, 0, -1.0), parent=f"L_UpperLeg_{s}")
    add(f"L_Foot_{s}",     (sx, 0, -1.0), (sx, 0.2, -1.2), parent=f"L_LowerLeg_{s}")

bpy.ops.object.mode_set(mode='OBJECT')

PARENT_MAP = {
    "Bot_Body":        "Spine",
    "Bot_Head":        "Head",
    "Bot_Antenna":     "Head",
    "Bot_AntennaBulb": "Head",
    "Bot_EyeL":        "Head",
    "Bot_EyeR":        "Head",
    "Bot_Mouth":       "Head",
}
for s in (-1, 1):
    a = abs(s)
    PARENT_MAP[f"Bot_ArmUpper_{a}"] = f"L_UpperArm_{s}"
    PARENT_MAP[f"Bot_ArmLower_{a}"] = f"L_Forearm_{s}"
    PARENT_MAP[f"Bot_Hand_{a}"]     = f"L_Hand_{s}"
    PARENT_MAP[f"Bot_LegUpper_{a}"] = f"L_UpperLeg_{s}"
    PARENT_MAP[f"Bot_LegLower_{a}"] = f"L_LowerLeg_{s}"
    PARENT_MAP[f"Bot_Foot_{a}"]     = f"L_Foot_{s}"

arm_obj = bpy.data.objects["Bot_Armature"]
for child_name, _ in PARENT_MAP.items():
    child = bpy.data.objects.get(child_name)
    if child is None:
        continue
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    child.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type='BONE', keep_transform=True)

bpy.ops.object.select_all(action='DESELECT')
arm_obj.select_set(True)
bpy.context.view_layer.objects.active = arm_obj
bpy.ops.view3d.view_selected()
'@
}

# ---------------------------------------------------------------------------
# 5. Screenshot + export
# ---------------------------------------------------------------------------
$shotPath = Join-Path $OutDir "robot_viewport.png"
$glbPath  = Join-Path $OutDir "robot.glb"

Write-Host "==> Screenshot -> $shotPath"
$null = Call-McpTool -Tool "screenshot_viewport" -Arguments @{ output_path = $shotPath }

Write-Host "==> Export GLB -> $glbPath"
$null = Call-McpTool -Tool "export_asset" -Arguments @{
    file_path = $glbPath
    include_skeleton = $true
    include_animations = $true
}

Write-Host ""
Write-Host "=== Done ==="
Write-Host "Screenshot: $shotPath"
Write-Host "GLB:        $glbPath"
if (Test-Path $glbPath -PathType Leaf) {
    Write-Host "GLB size:   $((Get-Item $glbPath).Length) bytes"
}
