$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Development Python is missing. Follow README setup first."
}

$startedAt = Get-Date
& $python -m unittest backend.tests.test_core_flow_e2e -v
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$elapsed = (Get-Date) - $startedAt
Write-Host ("Core flow verification passed in {0:N2} seconds." -f $elapsed.TotalSeconds)
