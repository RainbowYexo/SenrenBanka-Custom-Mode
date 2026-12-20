<#
.SYNOPSIS
    Verify MOD startup configuration and launch authentic Steam SenrenBanka read-only.
    Never modifies any file inside the Steam game directory.
#>
param(
    [ValidateSet('Normal', 'PreviewBridge')]
    [string]$Mode = 'Normal',
    [switch]$DebugLog,
    [switch]$DryRun,
    [string]$SteamGameDir = '',
    [string]$CfuPath = (Join-Path $env:APPDATA 'YuzuSoft\SenrenBanka\senrenbanka.cfu')
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$enableScript = Join-Path $root 'enable_mod.ps1'

if (-not (Test-Path -LiteralPath $enableScript)) {
    throw "Missing enable_mod.ps1: $enableScript"
}
if (-not (Test-Path -LiteralPath $CfuPath)) {
    throw "Cannot find official config file: $CfuPath. Launch the game once via Steam first."
}

$targetScript = if ($Mode -eq 'PreviewBridge') {
    Join-Path $root 'SenrenBankaCustomMod\diagnostics\run_preview_bridge.tjs'
} else {
    Join-Path $root 'SenrenBankaCustomMod\bootstrap\startup.tjs'
}
if (-not (Test-Path -LiteralPath $targetScript)) {
    throw "Target startup script not found: $targetScript"
}

# Read-only Steam game directory detection (never modifies game dir)
function Find-SteamGameDir([string]$Override) {
    if ($Override -and (Test-Path -LiteralPath (Join-Path $Override 'SenrenBanka.exe'))) {
        return $Override
    }
    if ($env:SENRENBANKA_GAME_DIR -and (Test-Path -LiteralPath (Join-Path $env:SENRENBANKA_GAME_DIR 'SenrenBanka.exe'))) {
        return $env:SENRENBANKA_GAME_DIR
    }
    try {
        $regPath = (Get-ItemProperty -Path 'HKCU:\Software\Valve\Steam' -Name 'SteamPath' -ErrorAction Stop).SteamPath
        if ($regPath) {
            $direct = Join-Path $regPath 'steamapps\common\SenrenBanka'
            if (Test-Path -LiteralPath (Join-Path $direct 'SenrenBanka.exe')) { return $direct }
            $vdf = Join-Path $regPath 'steamapps\libraryfolders.vdf'
            if (Test-Path -LiteralPath $vdf) {
                $content = Get-Content -LiteralPath $vdf -Raw -Encoding UTF8
                $matches = [regex]::Matches($content, '"path"\s+"([^"]+)"')
                foreach ($m in $matches) {
                    $lib = $m.Groups[1].Value -replace '\\\\', '\'
                    $cand = Join-Path $lib 'steamapps\common\SenrenBanka'
                    if (Test-Path -LiteralPath (Join-Path $cand 'SenrenBanka.exe')) { return $cand }
                }
            }
        }
    } catch {}
    foreach ($drv in (Get-PSDrive -PSProvider FileSystem | Select-Object -ExpandProperty Root)) {
        foreach ($rel in @('Steam\steamapps\common\SenrenBanka', 'Program Files (x86)\Steam\steamapps\common\SenrenBanka')) {
            $cand = Join-Path $drv $rel
            if (Test-Path -LiteralPath (Join-Path $cand 'SenrenBanka.exe')) { return $cand }
        }
    }
    return ''
}

$gameDir = Find-SteamGameDir $SteamGameDir
if ($gameDir) {
    Write-Host "[CHECK] Steam game directory (read-only): $gameDir"
} else {
    Write-Host "[WARN] Steam game directory not auto-detected locally; Steam protocol will still be used."
}

if ($DryRun) {
    Write-Host "[DRY-RUN] Mode=$Mode"
    Write-Host "[DRY-RUN] Config=$CfuPath (exists)"
    Write-Host "[DRY-RUN] StartupScript=$targetScript (exists)"
    Write-Host "[DRY-RUN] Would invoke enable_mod.ps1 and launch steam://rungameid/1144400"
    exit 0
}

$enableArgs = @{
    StartupScript = $targetScript
    CfuPath       = $CfuPath
}
if ($DebugLog) {
    $enableArgs['DebugLog'] = $true
}
& $enableScript @enableArgs

Write-Host "[LAUNCH] Starting SenrenBanka via Steam protocol (Mode=$Mode)..."
Start-Process 'steam://rungameid/1144400'
Write-Host "[OK] Launch signal sent to Steam. Game directory remains unmodified."
