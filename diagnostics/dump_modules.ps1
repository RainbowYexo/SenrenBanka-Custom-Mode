param([string]$OutPath)
$ErrorActionPreference = 'Stop'
$gp = Get-Process SenrenBanka -ErrorAction SilentlyContinue
if (-not $gp) {
    Write-Output "NOT_RUNNING"
    exit 1
}
$lines = $gp | ForEach-Object { $_.Modules } | Select-Object ModuleName, FileName | Sort-Object ModuleName
$text = $lines | Format-Table -AutoSize | Out-String -Width 300
if ($OutPath) {
    $text | Set-Content -Path $OutPath -Encoding UTF8
}
$lines | Where-Object { $_.FileName -match 'SenrenBanka|plugin|\.tpm|steam' } | ForEach-Object {
    Write-Output "$($_.ModuleName) => $($_.FileName)"
}
