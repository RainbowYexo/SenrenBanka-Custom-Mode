<#
.SYNOPSIS
    Start the SenrenBanka Story Editor local web server safely on 127.0.0.1.
    Checks Python, prevents duplicate instances, records exact PID metadata, and writes logs.
#>
param(
    [int]$Port = 18450,
    [switch]$NoBrowser,
    [string]$SteamGameDir = ''
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$serverScript = Join-Path $root 'editor\server\server.py'
$dataDir = Join-Path $root 'editor\data'
$pidFile = Join-Path $dataDir 'editor_server.pid.json'
$logFile = Join-Path $dataDir 'editor_server.log'
$errFile = Join-Path $dataDir 'editor_server.err.log'
$url = "http://127.0.0.1:$Port/"
$healthUrl = "http://127.0.0.1:$Port/api/health"

if (-not (Test-Path -LiteralPath $serverScript)) {
    throw "Editor server script not found: $serverScript"
}

# 1. Verify Python availability
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) {
    throw "Python 3 not found in PATH. Please install Python 3.12+ and retry."
}
$pyVer = (& python --version 2>&1) -join ' '
Write-Host "[CHECK] $pyVer"

# 2. Check if port is already listening
function Get-HealthResponse([string]$TargetUrl) {
    try {
        return Invoke-RestMethod -Uri $TargetUrl -Method Get -TimeoutSec 2 -ErrorAction Stop
    } catch {
        return $null
    }
}

$existingConn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existingConn) {
    $health = Get-HealthResponse $healthUrl
    if ($health -and $health.ok -and $health.service -eq 'SenrenBanka Story Editor') {
        Write-Host "[INFO] SenrenBanka Story Editor v$($health.version) is already running at $url"
        if (-not $NoBrowser) {
            Start-Process $url
        }
        exit 0
    }
    $ownerPid = ($existingConn | Select-Object -First 1).OwningProcess
    throw "Port $Port is already occupied by PID $ownerPid (not SenrenBanka Story Editor). Retry with -Port <otherPort>."
}

# 3. Prepare log/data directory and optional env overrides
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
$prevGameDir = $env:SENRENBANKA_GAME_DIR
if ($SteamGameDir) {
    $env:SENRENBANKA_GAME_DIR = $SteamGameDir
}

try {
    $launcherCode = @"
import os, subprocess, sys
root, py, script, port, log_p, err_p = sys.argv[1:7]
flags = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
with open(log_p, 'wb') as out_f, open(err_p, 'wb') as err_f:
    p = subprocess.Popen(
        [py, '-u', script, '--host', '127.0.0.1', '--port', port],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stdout=out_f,
        stderr=err_f,
        close_fds=True,
        creationflags=flags,
    )
print(p.pid)
"@
    $spawnedPidStr = (& $pyCmd.Source -c $launcherCode $root $pyCmd.Source $serverScript "$Port" $logFile $errFile 2>&1) -join ''
    $spawnedPidStr = $spawnedPidStr.Trim()
    if ($LASTEXITCODE -ne 0 -or -not ($spawnedPidStr -match '^\d+$')) {
        throw "Failed to launch detached editor server: $spawnedPidStr"
    }
    $spawnedPid = [int]$spawnedPidStr
    $proc = Get-Process -Id $spawnedPid -ErrorAction SilentlyContinue
} finally {
    if ($SteamGameDir) {
        if ($null -eq $prevGameDir) { Remove-Item Env:SENRENBANKA_GAME_DIR -ErrorAction SilentlyContinue }
        else { $env:SENRENBANKA_GAME_DIR = $prevGameDir }
    }
}

# 4. Wait for /api/health readiness (up to 10s)
$health = $null
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 250
    $proc = Get-Process -Id $spawnedPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        $errText = if (Test-Path -LiteralPath $errFile) { Get-Content -LiteralPath $errFile -Raw } else { '' }
        throw "Editor server (PID $spawnedPid) exited early. $errText"
    }
    $health = Get-HealthResponse $healthUrl
    if ($health -and $health.ok) { break }
}

if (-not $health -or -not $health.ok) {
    try { Stop-Process -Id $spawnedPid -Force -ErrorAction SilentlyContinue } catch {}
    throw "Timed out waiting for editor server health check at $healthUrl. Check log: $errFile"
}

# 5. Record exact PID metadata so stop_editor.ps1 only stops its own server
$meta = [ordered]@{
    pid         = $spawnedPid
    port        = $Port
    url         = $url
    version     = "$($health.version)"
    startedAt   = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    ipcDir      = "$($health.ipcDir)"
    logFile     = $logFile
    errFile     = $errFile
    scriptMatch = 'editor/server/server.py'
}
$metaJson = $meta | ConvertTo-Json -Depth 4
[System.IO.File]::WriteAllText($pidFile, $metaJson, (New-Object System.Text.UTF8Encoding($false)))

Write-Host "[OK] SenrenBanka Story Editor v$($health.version) started!"
Write-Host "     URL     : $url"
Write-Host "     PID     : $spawnedPid"
Write-Host "     IPC Dir : $($health.ipcDir)"
Write-Host "     Log     : $logFile"
if ($health.steamGameDir) {
    Write-Host "     GameDir : $($health.steamGameDir)"
} else {
    Write-Host "     GameDir : (not auto-detected; set SENRENBANKA_GAME_DIR or pass -SteamGameDir)"
}

if (-not $NoBrowser) {
    Start-Process $url
}
