<#
.SYNOPSIS
    Safely enable SenrenBanka Custom Mode via the official KiriKiriZ senrenbanka.cfu `startup=` option.
    Does NOT modify any file inside the Steam game directory.
#>
param(
    [string]$StartupScript = '',
    [switch]$DebugLog,
    [string]$CfuPath = (Join-Path $env:APPDATA 'YuzuSoft\SenrenBanka\senrenbanka.cfu')
)

$ErrorActionPreference = 'Stop'
$modRoot = Join-Path $PSScriptRoot 'SenrenBankaCustomMod'
$configDir = Join-Path $modRoot 'config'
$origBackup = Join-Path $configDir 'senrenbanka.cfu.orig'
$origShaFile = Join-Path $configDir 'senrenbanka.cfu.orig.sha256'

if (-not $StartupScript) {
    $StartupScript = Join-Path $modRoot 'bootstrap\startup.tjs'
}
if (-not (Test-Path $CfuPath)) {
    throw "Cannot find official config file: $CfuPath"
}
if (-not (Test-Path $StartupScript)) {
    throw "Startup script does not exist: $StartupScript"
}

New-Item -ItemType Directory -Force -Path $configDir | Out-Null

# 1. Preserve pristine original backup ONCE (never overwrite it).
if (-not (Test-Path $origBackup)) {
    Copy-Item -LiteralPath $CfuPath -Destination $origBackup -Force
    $sha = (Get-FileHash -LiteralPath $origBackup -Algorithm SHA256).Hash
    Set-Content -LiteralPath $origShaFile -Value $sha -Encoding Ascii -NoNewline
    Write-Host "[BACKUP] Saved pristine original config -> $origBackup"
    Write-Host "[BACKUP] SHA-256: $sha"
} else {
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $tsBackup = Join-Path $configDir "senrenbanka.cfu.$stamp.bak"
    Copy-Item -LiteralPath $CfuPath -Destination $tsBackup -Force
    Write-Host "[BACKUP] Existing pristine backup preserved. Snapshot saved -> $tsBackup"
}

# 2. Hex-escape values per KiriKiriZ .cfu specification (\xNN per Unicode codepoint).
function ConvertTo-KrkrEscaped([string]$Text) {
    $sb = New-Object System.Text.StringBuilder
    foreach ($ch in $Text.ToCharArray()) {
        $code = [int][char]$ch
        if ($code -le 0xFF) {
            [void]$sb.Append(('\x{0:x2}' -f $code))
        } else {
            [void]$sb.Append(('\x{0:x4}' -f $code))
        }
    }
    return $sb.ToString()
}

# Always start from the pristine original content so repeated enable calls never duplicate keys.
$baseLines = Get-Content -LiteralPath $origBackup -Encoding Ascii | Where-Object {
    $_ -notmatch '^\s*(startup|forcelog|logerror)\s*='
}

$normScript = ($StartupScript -replace '\\', '/')
$addLines = @("startup=`"$(ConvertTo-KrkrEscaped $normScript)`"")
if ($DebugLog) {
    $yes = ConvertTo-KrkrEscaped 'yes'
    $addLines += "forcelog=`"$yes`""
    $addLines += "logerror=`"$yes`""
}

$finalLines = @($baseLines) + $addLines
[System.IO.File]::WriteAllLines($CfuPath, $finalLines, [System.Text.Encoding]::ASCII)

# 3. Validate written .cfu syntax for our appended keys.
$written = Get-Content -LiteralPath $CfuPath -Encoding Ascii
$hasStartup = ($written | Where-Object { $_ -match '^startup="(\\x[0-9a-fA-F]{2,4})+"$' }).Count -eq 1
if (-not $hasStartup) {
    Copy-Item -LiteralPath $origBackup -Destination $CfuPath -Force
    throw "Validation failed after writing .cfu; automatically restored pristine backup."
}

Write-Host "[OK] Enabled SenrenBanka Custom Mode in: $CfuPath"
Write-Host "     startup -> $normScript"
if ($DebugLog) {
    Write-Host "     forcelog/logerror -> yes"
}
Write-Host "     Game directory was NOT modified."
