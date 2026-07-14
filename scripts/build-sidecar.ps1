$ErrorActionPreference = "Stop"

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$python = Join-Path $root ".venv\Scripts\python.exe"
$entry = Join-Path $root "backend\sidecar.py"
$buildRoot = Join-Path $root "apps\desktop\build"
$distPath = Join-Path $buildRoot "sidecar"
$workPath = Join-Path $buildRoot "sidecar-work"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python was not found in .venv. Install backend\requirements-dev.txt first."
}

New-Item -ItemType Directory -Force -Path $buildRoot | Out-Null

& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --name novel-agent-backend `
    --paths $root `
    --collect-all uvicorn `
    --distpath $distPath `
    --workpath $workPath `
    --specpath $buildRoot `
    $entry

if ($LASTEXITCODE -ne 0) {
    throw "Sidecar build failed with exit code $LASTEXITCODE."
}

$executable = Join-Path $distPath "novel-agent-backend.exe"
if (-not (Test-Path -LiteralPath $executable)) {
    throw "Sidecar executable was not created: $executable"
}

Write-Output "Sidecar built: $executable"
