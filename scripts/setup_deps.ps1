# Install the fastmcp Python package into Blender's bundled Python.
#
# Why this is a separate step:
#   The Blender MCP add-on uses the official `mcp.server.fastmcp.FastMCP`
#   high-level API from the `fastmcp` package (which depends on `mcp`
#   1.x). Blender ships its own Python interpreter with no third-party
#   packages, so we have to install the dependency into that
#   interpreter ourselves.
#
# This script:
#   1. Locates Blender 5.2's Python executable.
#   2. Bootstraps pip if it isn't already present.
#   3. Runs `pip install --upgrade fastmcp` in that interpreter.
#   4. Verifies the install by importing `mcp.server.fastmcp.FastMCP`.
#
# Run from the repo root:
#     pwsh ./scripts/setup_deps.ps1
#     pwsh ./scripts/setup_deps.ps1 -BlenderExe 'D:\Apps\Blender\blender.exe'
[CmdletBinding()]
param(
    [string]$BlenderExe = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true

if (-not (Test-Path $BlenderExe -PathType Leaf)) {
    throw "Blender not found at '$BlenderExe'. Pass -BlenderExe to point at your install."
}

$blenderDir = Split-Path $BlenderExe -Parent
$pythonExe = Join-Path $blenderDir "5.2\python\bin\python.exe"
if (-not (Test-Path $pythonExe -PathType Leaf)) {
    # Older layout: python next to the executable.
    $alt = Join-Path $blenderDir "python\bin\python.exe"
    if (Test-Path $alt -PathType Leaf) { $pythonExe = $alt }
    else { $alt2 = Join-Path $blenderDir "bin\python.exe"
           if (Test-Path $alt2 -PathType Leaf) { $pythonExe = $alt2 }
           else { throw "Could not find Blender's Python at '$pythonExe' or any expected variant." } }
}

Write-Host "Blender:    $BlenderExe"
Write-Host "Python:     $pythonExe"

$ver = & $pythonExe --version 2>&1
Write-Host "Version:    $ver"

# Bootstrap pip (idempotent). ensurepip is bundled with Python 3.13.
Write-Host "`n==> Bootstrapping pip (idempotent)"
& $pythonExe -m ensurepip --upgrade 2>&1 | Select-Object -First 5
if ($LASTEXITCODE -ne 0) {
    Write-Host "ensurepip failed; trying get-pip.py fallback."
    $getpip = Join-Path $env:TEMP "get-pip.py"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $getpip -UseBasicParsing
    & $pythonExe $getpip 2>&1 | Select-Object -First 10
    if ($LASTEXITCODE -ne 0) { throw "Could not bootstrap pip." }
}

# Install the dependency. --upgrade so re-runs are safe.
Write-Host "`n==> Installing fastmcp into Blender's Python"
& $pythonExe -m pip install --upgrade "fastmcp" 2>&1 | Select-Object -Last 20
if ($LASTEXITCODE -ne 0) { throw "pip install fastmcp failed." }

# Verify.
Write-Host "`n==> Verifying"
$probe = @'
from mcp.server.fastmcp import FastMCP
import mcp, fastmcp
print("mcp version:", getattr(mcp, "__version__", "?"))
print("fastmcp version:", getattr(fastmcp, "__version__", "?"))
print("FastMCP OK")
'@
& $pythonExe -c $probe
if ($LASTEXITCODE -ne 0) { throw "FastMCP import failed after install." }

Write-Host "`n=== Done. You can now start the Blender MCP add-on in Blender. ==="
