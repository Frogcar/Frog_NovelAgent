$ErrorActionPreference = "Stop"

function Get-TestShortcuts([string]$targetRoot) {
    $shell = New-Object -ComObject WScript.Shell
    $roots = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("StartMenu"))
    foreach ($shortcutRoot in $roots) {
        Get-ChildItem -LiteralPath $shortcutRoot -Filter "*.lnk" -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
            try {
                $target = $shell.CreateShortcut($_.FullName).TargetPath
                if ($target -and ([IO.Path]::GetFullPath($target)).StartsWith($targetRoot, [StringComparison]::OrdinalIgnoreCase)) {
                    $_
                }
            }
            catch {
                # Ignore unrelated shortcuts that cannot be inspected.
            }
        }
    }
}

function Get-TestUninstallEntries([string]$targetRoot) {
    $uninstallRoot = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall"
    Get-ChildItem -LiteralPath $uninstallRoot -ErrorAction SilentlyContinue | Where-Object {
        $details = Get-ItemProperty -LiteralPath $_.PSPath -ErrorAction SilentlyContinue
        $details.UninstallString -and $details.UninstallString.Contains($targetRoot)
    }
}

function Invoke-TestUninstaller([string]$installRoot) {
    $uninstaller = Get-ChildItem -LiteralPath $installRoot -Filter "Uninstall*.exe" -File -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
    if (-not $uninstaller) { return $false }
    $result = Start-Process -FilePath $uninstaller -ArgumentList @("/S", "/currentuser") -PassThru -Wait -WindowStyle Hidden
    if ($result.ExitCode -ne 0) { throw "NSIS uninstaller failed with exit code $($result.ExitCode)." }
    return $true
}

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$python = Join-Path $root ".venv\Scripts\python.exe"
$installer = Join-Path $root "release\NovelAgent-Setup-0.1.0-x64.exe"

foreach ($required in @($python, $installer)) {
    if (-not (Test-Path -LiteralPath $required)) {
        throw "Required package artifact is missing: $required"
    }
}

$tempRoot = [IO.Path]::GetFullPath((Join-Path ([IO.Path]::GetTempPath()) ("novel-agent-package-" + [guid]::NewGuid())))
$appData = Join-Path $tempRoot "AppData\Roaming"
$localAppData = Join-Path $tempRoot "AppData\Local"
$userData = Join-Path $appData "NovelAgent"
$dataDir = Join-Path $userData "data"
$logPath = Join-Path $userData "logs\sidecar.log"
$installDir = Join-Path $tempRoot "InstalledNovelAgent"
$sidecar = Join-Path $installDir "resources\sidecar\novel-agent-backend.exe"
New-Item -ItemType Directory -Force -Path $dataDir, $localAppData | Out-Null

$environmentNames = @("APPDATA", "LOCALAPPDATA", "NOVEL_AGENT_USER_DATA_DIR", "PATH")
$oldEnvironment = @{}
foreach ($name in $environmentNames) {
    $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
}

$process = $null
try {
    & $python (Join-Path $root "scripts\package-fixture.py") seed $dataDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the upgrade fixture." }

    $env:APPDATA = $appData
    $env:LOCALAPPDATA = $localAppData
    $env:NOVEL_AGENT_USER_DATA_DIR = $userData
    $env:PATH = Join-Path $env:SystemRoot "System32"

    $installProcess = Start-Process -FilePath $installer -ArgumentList @("/S", "/D=$installDir") -PassThru -Wait -WindowStyle Hidden
    if ($installProcess.ExitCode -ne 0) { throw "NSIS installation failed with exit code $($installProcess.ExitCode)." }
    $executable = Get-ChildItem -LiteralPath $installDir -Filter "*.exe" -File |
        Where-Object { $_.Name -notlike "Uninstall*" } |
        Select-Object -First 1 -ExpandProperty FullName
    if (-not $executable) { throw "Installed desktop executable is missing." }
    foreach ($installedArtifact in @($executable, $sidecar)) {
        if (-not (Test-Path -LiteralPath $installedArtifact)) {
            throw "Installed package artifact is missing: $installedArtifact"
        }
    }

    $process = Start-Process -FilePath $executable -PassThru -WindowStyle Hidden

    $ready = $false
    for ($attempt = 0; $attempt -lt 180; $attempt += 1) {
        if ($process.HasExited) { throw "Packaged desktop app exited before becoming ready." }
        if (Test-Path -LiteralPath $logPath) {
            $logText = Get-Content -LiteralPath $logPath -Raw -ErrorAction SilentlyContinue
            if ($logText -match "Uvicorn running") { $ready = $true; break }
        }
        Start-Sleep -Milliseconds 250
    }
    if (-not $ready) { throw "Packaged Sidecar did not become ready within 45 seconds." }

    $process.CloseMainWindow() | Out-Null
    $process.WaitForExit(8000) | Out-Null
    if (-not $process.HasExited) {
        Stop-Process -Id $process.Id -Force
        $process.WaitForExit()
    }
    $process = $null

    $sidecarExited = $false
    for ($attempt = 0; $attempt -lt 40; $attempt += 1) {
        $remainingSidecars = @(Get-Process -Name "novel-agent-backend" -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq $sidecar })
        if ($remainingSidecars.Count -eq 0) { $sidecarExited = $true; break }
        Start-Sleep -Milliseconds 250
    }
    if (-not $sidecarExited) { throw "Packaged Sidecar remained after the desktop process exited." }

    $upgradeProcess = Start-Process -FilePath $installer -ArgumentList @("/S", "/D=$installDir") -PassThru -Wait -WindowStyle Hidden
    if ($upgradeProcess.ExitCode -ne 0) { throw "NSIS upgrade installation failed with exit code $($upgradeProcess.ExitCode)." }

    & $python (Join-Path $root "scripts\package-fixture.py") inspect $dataDir
    if ($LASTEXITCODE -ne 0) { throw "Packaged upgrade did not preserve the fixture project." }

    $testShortcuts = @(Get-TestShortcuts $installDir)
    if (-not (Invoke-TestUninstaller $installDir)) { throw "Installed NSIS uninstaller is missing." }
    & $python (Join-Path $root "scripts\package-fixture.py") inspect $dataDir
    if ($LASTEXITCODE -ne 0) { throw "Uninstall unexpectedly removed the fixture project." }
    if (@(Get-TestUninstallEntries $installDir).Count -ne 0) { throw "Test uninstall registration remained after uninstall." }
    if (@($testShortcuts | Where-Object { Test-Path -LiteralPath $_.FullName }).Count -ne 0) {
        throw "Test shortcuts remained after uninstall."
    }

    Write-Output "Windows NSIS install, runtime, database upgrade, and reinstall verification passed without Python or Node on runtime PATH."
    Write-Output "Installer: $installer"
}
catch {
    if (Test-Path -LiteralPath $logPath) {
        Write-Output "--- Packaged sidecar log ---"
        Get-Content -LiteralPath $logPath -Raw -ErrorAction SilentlyContinue | Write-Output
    }
    if ($null -ne $process) {
        Write-Output "Desktop process exited: $($process.HasExited)"
        if ($process.HasExited) { Write-Output "Desktop exit code: $($process.ExitCode)" }
    }
    throw
}
finally {
    if ($null -ne $process -and -not $process.HasExited) {
        Stop-Process -Id $process.Id -Force
        $process.WaitForExit()
    }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], "Process")
    }
    Get-Process -Name "novel-agent-backend" -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $sidecar } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $installDir) {
        Invoke-TestUninstaller $installDir | Out-Null
    }
    Get-TestShortcuts $installDir | Remove-Item -Force -ErrorAction SilentlyContinue
    Get-TestUninstallEntries $installDir | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    if ((Test-Path -LiteralPath $tempRoot) -and $tempRoot.StartsWith([IO.Path]::GetTempPath(), [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force
    }
}
