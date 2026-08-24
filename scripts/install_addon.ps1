# Install the Blender add-on.
#
#   1. Zips addon/blender_mcp_addon/ into build/blender_mcp_addon.zip
#   2. Copies to %APPDATA%\Blender Foundation\Blender\<version>\scripts\addons\
#
# Run from repo root:
#     pwsh ./scripts/install_addon.ps1
#     pwsh ./scripts/install_addon.ps1 -OpenInBlender
[CmdletBinding()]
param(
    [switch]$OpenInBlender,
    [string]$BlenderExe = ""
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$addonSrc = Join-Path $repoRoot "addon\blender_mcp_addon"
$buildDir = Join-Path $repoRoot "build"
$zipPath = Join-Path $buildDir "blender_mcp_addon.zip"

if (-not (Test-Path $addonSrc -PathType Container)) {
    throw "Add-on source not found: $addonSrc"
}

if (-not (Test-Path $buildDir -PathType Container)) {
    New-Item -ItemType Directory -Path $buildDir | Out-Null
}
if (Test-Path $zipPath) {
    Remove-Item $zipPath -Force
}

# Create zip archive directly
Compress-Archive -Path (Join-Path $addonSrc "*") -DestinationPath $zipPath -Force
Write-Host "Built: $zipPath"

# Discover Blender versions in AppData
$blenderRoot = Join-Path $env:APPDATA "Blender Foundation\Blender"
if (Test-Path $blenderRoot) {
    $versionDirs = Get-ChildItem -Path $blenderRoot -Directory
    foreach ($vDir in $versionDirs) {
        $addonsDir = Join-Path $vDir.FullName "scripts\addons"
        if (-not (Test-Path $addonsDir)) {
            New-Item -ItemType Directory -Path $addonsDir -Force | Out-Null
        }
        $destDir = Join-Path $addonsDir "blender_mcp_addon"
        if (Test-Path $destDir) {
            Remove-Item -Path $destDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        New-Item -ItemType Directory -Path $destDir -Force | Out-Null
        Copy-Item -Path (Join-Path $addonSrc "*") -Destination $destDir -Recurse -Force
        Copy-Item -Path $zipPath -Destination (Join-Path $addonsDir "blender_mcp_addon.zip") -Force
        Write-Host "Installed to Blender $($vDir.Name): $destDir"
    }
} else {
    Write-Host "No Blender AppData folder found. Use the built zip in Blender Preferences -> Add-ons -> Install."
}

if ($OpenInBlender -and $BlenderExe -and (Test-Path $BlenderExe)) {
    Write-Host "Opening Blender and enabling add-on..."
    Start-Process -FilePath $BlenderExe -ArgumentList "--python-expr `"import bpy; bpy.ops.preferences.addon_enable(module='blender_mcp_addon')`"" -Wait
}
