<#
.SYNOPSIS
    Safely stop the SenrenBanka Story Editor process started by start_editor.ps1.
    Never kills unrelated Python processes. Cleans up recorded temp IPC directory.
#>
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$pidFile = Join-Path $root 'editor\data\editor_server.pid.json'
$ipcHint = Join-Path $root 'SenrenBankaCustomMod\config\preview_ipc_dir.txt'

if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Host "[INFO] No active editor PID record found ($pidFile). Nothing to stop."
    exit 0
}

$raw = Get-Content -LiteralPath $pidFile -Raw -Encoding UTF8
$meta = $raw | ConvertFrom-Json
$targetPid = [int]$meta.pid
$ipcDir = "$($meta.ipcDir)"

$stopped = $false
$procInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $targetPid" -ErrorAction SilentlyContinue
if ($procInfo) {
    $cmdLine = "$($procInfo.CommandLine)" -replace '\\', '/'
    if ($cmdLine -like '*editor/server/server.py*' -or ($cmdLine -like '*editor*' -and $cmdLine -like '*server.py*')) {
        Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 300
        $stopped = $true
        Write-Host "[OK] Stopped SenrenBanka Story Editor PID $targetPid (port $($meta.port))."
    } else {
        Write-Host "[WARN] PID $targetPid does not match SenrenBanka Story Editor command line; refusing to terminate it."
    }
} else {
    Write-Host "[INFO] Recorded editor PID $targetPid is already exited."
}

# Remove PID metadata file
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue

# Clean up recorded IPC directory strictly inside %TEMP%
if ($ipcDir) {
    $tempRoot = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\', '/').ToLowerInvariant()
    try {
        $resolvedIpc = [System.IO.Path]::GetFullPath($ipcDir).TrimEnd('\', '/')
        if ($resolvedIpc.ToLowerInvariant().StartsWith($tempRoot + '\') -and
            (Split-Path -Leaf $resolvedIpc) -like 'SenrenBankaEditorPreview*') {
            if (Test-Path -LiteralPath $resolvedIpc) {
                Remove-Item -LiteralPath $resolvedIpc -Recurse -Force -ErrorAction SilentlyContinue
                Write-Host "[OK] Cleaned temp IPC dir: $resolvedIpc"
            }
        }
    } catch {
        Write-Host "[WARN] Could not clean IPC dir: $ipcDir"
    }
}

# Remove preview_ipc_dir.txt hint if it points to the cleaned IPC dir
if (Test-Path -LiteralPath $ipcHint) {
    try {
        $hintText = (Get-Content -LiteralPath $ipcHint -Raw -Encoding Unicode).Trim() -replace '\\', '/'
        $normRecorded = ($ipcDir -replace '\\', '/').TrimEnd('/')
        if (-not $normRecorded -or $hintText.TrimEnd('/').ToLowerInvariant() -eq $normRecorded.ToLowerInvariant()) {
            Remove-Item -LiteralPath $ipcHint -Force -ErrorAction SilentlyContinue
            Write-Host "[OK] Removed preview IPC hint file."
        }
    } catch {
        Remove-Item -LiteralPath $ipcHint -Force -ErrorAction SilentlyContinue
    }
}

if (-not $stopped) {
    Write-Host "[INFO] Cleanup finished."
}
