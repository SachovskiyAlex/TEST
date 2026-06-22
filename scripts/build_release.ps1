$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptRoot
$distRoot = Join-Path $projectRoot "dist"
$buildRoot = Join-Path $projectRoot "build"
$appRoot = Join-Path $distRoot "AgroCalc"
$entryPoint = Join-Path $projectRoot "src\main.py"
$iconPath = Join-Path $projectRoot "assets\icon.ico"

if (Test-Path $buildRoot) {
    Remove-Item -LiteralPath $buildRoot -Recurse -Force
}

if (Test-Path $appRoot) {
    Remove-Item -LiteralPath $appRoot -Recurse -Force
}

Push-Location $projectRoot
try {
    python -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --windowed `
        --name AgroCalc `
        --icon $iconPath `
        $entryPoint
}
finally {
    Pop-Location
}

$certPath = Join-Path $projectRoot "certs\global-bundle.pem"
if (Test-Path $certPath) {
    New-Item -ItemType Directory -Force -Path (Join-Path $appRoot "certs") | Out-Null
    Copy-Item -LiteralPath $certPath -Destination (Join-Path $appRoot "certs\global-bundle.pem") -Force
}

$configExample = Join-Path $projectRoot "config\agrocalc.env.example"
if (Test-Path $configExample) {
    Copy-Item -LiteralPath $configExample -Destination (Join-Path $appRoot "agrocalc.env.example") -Force
}

Write-Host ""
Write-Host "Build completed. Portable app folder:"
Write-Host $appRoot
