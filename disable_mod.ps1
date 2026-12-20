<#
.SYNOPSIS
    Restore the pristine original senrenbanka.cfu and verify SHA-256 integrity.
#>
param(
    [string]$CfuPath = (Join-Path $env:APPDATA 'YuzuSoft\SenrenBanka\senrenbanka.cfu')
)

$ErrorActionPreference = 'Stop'
$configDir = Join-Path $PSScriptRoot 'SenrenBankaCustomMod\config'
$origBackup = Join-Path $configDir 'senrenbanka.cfu.orig'
$origShaFile = Join-Path $configDir 'senrenbanka.cfu.orig.sha256'

if (-not (Test-Path $origBackup)) {
    throw "Pristine backup not found: $origBackup"
}

Copy-Item -LiteralPath $origBackup -Destination $CfuPath -Force
$actualSha = (Get-FileHash -LiteralPath $CfuPath -Algorithm SHA256).Hash

if (Test-Path $origShaFile) {
    $expectedSha = (Get-Content -LiteralPath $origShaFile -Raw).Trim()
    if ($actualSha -ne $expectedSha) {
        throw "SHA-256 mismatch after restore! Expected=$expectedSha Actual=$actualSha"
    }
    Write-Host "[OK] Restored pristine senrenbanka.cfu (SHA-256 verified: $actualSha)"
} else {
    Write-Host "[OK] Restored senrenbanka.cfu (SHA-256: $actualSha)"
}
