# Manage the Blender MCP Antigravity bridge as a detached background process.
#
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 start     # launch detached
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 stop      # stop the running bridge
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 restart   # stop then start
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 status    # PID + listening socket + upstream check
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 check     # upstream-only health probe
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 install-autostart  # Task Scheduler at logon
#   pwsh ./scripts/start_blender_mcp_bridge.ps1 uninstall-autostart
#
# Override the upstream with -Url / token via -Token / id via -Id.
[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet("start","stop","restart","status","check","install-autostart","uninstall-autostart","help")]
    [string]$Action = "start",

    [string]$Url = $env:BLENDER_MCP_URL,
    [string]$Token = $env:BLENDER_MCP_TOKEN,
    [string]$Id = $env:BLENDER_MCP_SERVER_ID,

    [string]$NodeExe = ""
)

$ErrorActionPreference = "Stop"

$repoRoot  = Resolve-Path (Join-Path $PSScriptRoot "..")
$script    = Join-Path $repoRoot "scripts\blender_mcp_proxy.js"
$stateDir  = Join-Path $env:LOCALAPPDATA "blender-mcp-bridge"
$pidFile   = Join-Path $stateDir "bridge.pid"
$logFile   = Join-Path $stateDir "bridge.log"
$taskName  = "BlenderMCPAntigravityBridge"

if (-not $Url)   { $Url   = "http://127.0.0.1:8765/mcp" }
if (-not $Id)    { $Id    = "blender" }
if (-not $NodeExe) {
    $cmd = Get-Command node -ErrorAction SilentlyContinue
    if (-not $cmd) { throw "Node.js 'node' not found in PATH. Install Node 18+ or pass -NodeExe." }
    $NodeExe = $cmd.Source
}

function Ensure-StateDir {
    if (-not (Test-Path $stateDir)) {
        New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
    }
}

function Read-Pid {
    if (Test-Path $pidFile) {
        $raw = (Get-Content -Path $pidFile -Raw -ErrorAction SilentlyContinue).Trim()
        if ($raw -match '^\d+$') { return [int]$raw }
    }
    return $null
}

function Test-Running($pid) {
    if (-not $pid) { return $false }
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$pid" -ErrorAction SilentlyContinue
    return ($null -ne $proc)
}

function Get-SocketPath {
    param([string]$id)
    if ($IsWindows -or $env:OS -eq "Windows_NT") {
        return "\\.\pipe\datacloud-mcp-$id"
    }
    return (Join-Path ([System.IO.Path]::GetTempPath()) "datacloud-mcp-$id.sock")
}

function Build-Env {
    $envPairs = @()
    $envPairs += "BLENDER_MCP_URL=$Url"
    $envPairs += "BLENDER_MCP_SERVER_ID=$Id"
    if ($Token) { $envPairs += "BLENDER_MCP_TOKEN=$Token" }
    return $envPairs
}

function Start-Bridge {
    Ensure-StateDir
    $existing = Read-Pid
    if (Test-Running $existing) {
        Write-Host "Bridge already running (PID $existing)."
        return
    }
    if (Test-Path $pidFile) { Remove-Item $pidFile -Force }

    # Build the env block Start-Process can consume.
    $envList = Build-Env
    $envArgs = @()
    foreach ($kv in $envList) { $envArgs += $kv }

    Write-Host "Starting bridge: $NodeExe $script"
    Write-Host "  id    = $Id"
    Write-Host "  url   = $Url"
    if ($Token) { Write-Host "  token = (set, hidden)" }

    # Use cmd.exe so we can pipe >NUL redirect AND detach the process tree.
    # Without `start /b`, Node inherits a console; with `Start-Process -WindowStyle Hidden`
    # we don't get a console at all, which is what we want for a background service.
    $proc = Start-Process `
        -FilePath $NodeExe `
        -ArgumentList "`"$script`"" `
        -WorkingDirectory $repoRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $logFile `
        -RedirectStandardError  $logFile `
        -PassThru `
        -Environment @{ BLENDER_MCP_URL=$Url; BLENDER_MCP_SERVER_ID=$Id; BLENDER_MCP_TOKEN=$Token } `
        -UseNewEnvironment:$false

    if (-not $proc) { throw "Failed to spawn bridge process." }
    $proc.Id | Out-File -FilePath $pidFile -Encoding ascii -Force
    Write-Host "Bridge started: PID $($proc.Id), log: $logFile"

    # Give it a moment to bind the pipe.
    Start-Sleep -Milliseconds 400
    if (-not (Test-Running $proc.Id)) {
        throw "Bridge exited immediately. Check log: $logFile"
    }
}

function Stop-Bridge {
    $pid = Read-Pid
    if (-not (Test-Running $pid)) {
        Write-Host "Bridge not running."
        if (Test-Path $pidFile) { Remove-Item $pidFile -Force }
        return
    }
    Write-Host "Stopping bridge PID $pid"
    try {
        Stop-Process -Id $pid -Force -ErrorAction Stop
    } catch {
        Write-Warning "Stop-Process failed: $_"
    }
    # Wait up to 3s for it to exit.
    for ($i = 0; $i -lt 30; $i++) {
        if (-not (Test-Running $pid)) { break }
        Start-Sleep -Milliseconds 100
    }
    if (Test-Path $pidFile) { Remove-Item $pidFile -Force }
    Write-Host "Stopped."
}

function Restart-Bridge {
    Stop-Bridge
    Start-Bridge
}

function Show-Status {
    $pid = Read-Pid
    $sock = Get-SocketPath -id $Id
    Write-Host "Bridge state:"
    if (Test-Running $pid) {
        Write-Host "  PID     : $pid (running)"
    } else {
        Write-Host "  PID     : (not running)"
    }
    Write-Host "  Pipe    : $sock"
    Write-Host "  URL     : $Url"
    Write-Host "  Id      : $Id"
    Write-Host "  Log     : $logFile"
    if (Test-Path $logFile) {
        Write-Host "  (tail log:)"
        Get-Content $logFile -Tail 5 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "    $_" }
    }
    Write-Host ""
    & $NodeExe $script --check
    if ($LASTEXITCODE -eq 0) { Write-Host "  upstream: OK" } else { Write-Host "  upstream: FAILED" }
}

function Check-Upstream {
    & $NodeExe $script --check
    if ($LASTEXITCODE -eq 0) { Write-Host "Upstream OK." } else { Write-Host "Upstream FAILED." }
}

function Install-AutoStart {
    Ensure-StateDir
    $ps = "`"$PSHOME\pwsh.exe`" -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" start -Url `"$Url`" -Id `"$Id`"" + ($(if ($Token) { " -Token `"$Token`"" } else { "" }))
    $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($existing) { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false }
    $action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c $ps"
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -RunLevel Highest -LogonType Interactive
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
    Write-Host "Installed scheduled task '$taskName' (AtLogOn)."
    Write-Host "It will run: $ps"
}

function Uninstall-AutoStart {
    $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-Host "Removed scheduled task '$taskName'."
    } else {
        Write-Host "No scheduled task '$taskName' to remove."
    }
}

function Show-Help {
    Get-Help $PSCommandPath -Detailed | Out-String | Write-Host
}

switch ($Action) {
    "start"    { Start-Bridge }
    "stop"     { Stop-Bridge }
    "restart"  { Restart-Bridge }
    "status"   { Show-Status }
    "check"    { Check-Upstream }
    "install-autostart"   { Install-AutoStart }
    "uninstall-autostart" { Uninstall-AutoStart }
    "help"     { Show-Help }
    default    { throw "Unknown action: $Action" }
}
