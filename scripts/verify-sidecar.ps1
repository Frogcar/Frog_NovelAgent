$ErrorActionPreference = "Stop"

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$executable = Join-Path $root "apps\desktop\build\sidecar\novel-agent-backend.exe"
if (-not (Test-Path -LiteralPath $executable)) {
    throw "Sidecar executable not found. Run npm run build:sidecar first."
}

$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = ([Net.IPEndPoint]$listener.LocalEndpoint).Port
$listener.Stop()

$tokenBytes = New-Object byte[] 32
$randomNumberGenerator = [Security.Cryptography.RandomNumberGenerator]::Create()
$randomNumberGenerator.GetBytes($tokenBytes)
$randomNumberGenerator.Dispose()
$token = [Convert]::ToBase64String($tokenBytes)
$instanceId = [guid]::NewGuid().ToString()
$tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$dataDir = [IO.Path]::GetFullPath((Join-Path $tempRoot ("novel-agent-sidecar-" + [guid]::NewGuid())))
if (-not $dataDir.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Sidecar verification data directory is outside the system temp directory."
}
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

$environmentNames = @(
    "NOVEL_AGENT_AUTH_TOKEN",
    "NOVEL_AGENT_DATA_DIR",
    "NOVEL_AGENT_HOST",
    "NOVEL_AGENT_INSTANCE_ID",
    "NOVEL_AGENT_LOG_DIR",
    "NOVEL_AGENT_PORT",
    "NOVEL_AGENT_RENDERER_ORIGIN",
    "PATH"
)
$oldEnvironment = @{}
foreach ($name in $environmentNames) {
    $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
}

$process = $null
try {
    $env:NOVEL_AGENT_AUTH_TOKEN = $token
    $env:NOVEL_AGENT_DATA_DIR = $dataDir
    $env:NOVEL_AGENT_HOST = "127.0.0.1"
    $env:NOVEL_AGENT_INSTANCE_ID = $instanceId
    $env:NOVEL_AGENT_LOG_DIR = $dataDir
    $env:NOVEL_AGENT_PORT = [string]$port
    $env:NOVEL_AGENT_RENDERER_ORIGIN = "http://127.0.0.1:5173"
    $env:PATH = Join-Path $env:SystemRoot "System32"

    $process = Start-Process -FilePath $executable -PassThru -WindowStyle Hidden
    $baseUrl = "http://127.0.0.1:$port"
    $health = $null
    for ($attempt = 0; $attempt -lt 60; $attempt += 1) {
        try {
            $health = Invoke-RestMethod -Uri "$baseUrl/health" -Method Get
            if ($health.status -eq "ok") { break }
        }
        catch {
            Start-Sleep -Milliseconds 250
        }
    }

    if ($null -eq $health -or $health.instanceId -ne $instanceId -or $health.apiVersion -ne "v1") {
        throw "Sidecar health did not return the expected instance and protocol."
    }

    $unauthorizedStatus = 0
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/api/v1/projects" -Method Get | Out-Null
    }
    catch {
        $unauthorizedStatus = [int]$_.Exception.Response.StatusCode
    }
    if ($unauthorizedStatus -ne 401) {
        throw "Unauthenticated business request was not rejected. Status: $unauthorizedStatus"
    }

    $headers = @{ Authorization = "Bearer $token" }
    $projects = Invoke-RestMethod -Uri "$baseUrl/api/v1/projects" -Headers $headers -Method Get
    if (@($projects).Count -ne 0) {
        throw "A fresh Sidecar database must not contain projects."
    }

    Invoke-RestMethod -Uri "$baseUrl/internal/shutdown" -Headers $headers -Method Post | Out-Null
    $process.WaitForExit(5000) | Out-Null
    if (-not $process.HasExited) {
        throw "Sidecar did not exit within the graceful shutdown deadline."
    }

    Write-Output "Sidecar verification passed: instance=$instanceId port=$port"
}
finally {
    if ($null -ne $process -and -not $process.HasExited) {
        Stop-Process -Id $process.Id -Force
        $process.WaitForExit()
    }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], "Process")
    }
    if ((Test-Path -LiteralPath $dataDir) -and $dataDir.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $dataDir -Recurse -Force
    }
}
