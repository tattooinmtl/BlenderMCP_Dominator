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

# Stage a clean copy of the add-on, excluding dev/build artifacts
$staging = Join-Path $buildDir "staging"
if (Test-Path $staging) {
    Remove-Item $staging -Recurse -Force
}
New-Item -ItemType Directory -Path $staging | Out-Null
Copy-Item -Path (Join-Path $addonSrc "*") -Destination $staging -Recurse -Force

Get-ChildItem -Path $staging -Recurse -Directory |
    Where-Object { $_.Name -in @("node_modules", ".git", "dist", "build", "__pycache__") } |
    ForEach-Object { Remove-Item $_.FullName -Recurse -Force }

Get-ChildItem -Path $staging -Recurse -File |
    Where-Object { $_.Name -like ".env*" -or $_.Name -eq ".gitignore" } |
    ForEach-Object { Remove-Item $_.FullName -Force }

# Create zip archive from the cleaned staging copy
Compress-Archive -Path (Join-Path $staging "*") -DestinationPath $zipPath -Force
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
        Copy-Item -Path (Join-Path $staging "*") -Destination $destDir -Recurse -Force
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
