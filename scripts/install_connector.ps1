# Install the MiniMax Plugin V1 into the local plugins directory.
#
# Copies ./connector/ to $env:USERPROFILE/.minimax/plugins/blender-mcp/
# and bumps the version in plugin.json if it already exists.
#
# Run from the repo root:
#     pwsh ./scripts/install_connector.ps1
[CmdletBinding()]
param(
    [string]$PluginsRoot = (Join-Path $env:USERPROFILE ".minimax\plugins"),
    [string]$TargetName = "blender-mcp"
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$srcDir = Join-Path $repoRoot "connector"
$destDir = Join-Path $PluginsRoot $TargetName

if (-not (Test-Path $srcDir -PathType Container)) {
    throw "Connector source not found: $srcDir"
}

if (Test-Path $destDir) {
    Write-Host "Existing plugin found at $destDir -- overwriting."
    Remove-Item $destDir -Recurse -Force
}
New-Item -ItemType Directory -Path $destDir -Force | Out-Null

Copy-Item -Path (Join-Path $srcDir ".minimax-plugin") -Destination (Join-Path $destDir ".minimax-plugin") -Recurse -Force
Copy-Item -Path (Join-Path $srcDir "servers") -Destination (Join-Path $destDir "servers") -Recurse -Force
if (Test-Path (Join-Path $srcDir "skills")) {
    Copy-Item -Path (Join-Path $srcDir "skills") -Destination (Join-Path $destDir "skills") -Recurse -Force
}
Copy-Item -Path (Join-Path $srcDir "icon.png") -Destination (Join-Path $destDir "icon.png") -Force
Copy-Item -Path (Join-Path $srcDir "README.md") -Destination (Join-Path $destDir "README.md") -Force

Write-Host "Installed MiniMax plugin to: $destDir"
Write-Host "MiniMax Code will auto-discover the local plugin on next session tick."
