$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$distRoot = Join-Path $projectRoot "dist"
$buildRoot = Join-Path $projectRoot "build"
$appRoot = Join-Path $distRoot "AgroCalc"

if (Test-Path $buildRoot) {
    Remove-Item -LiteralPath $buildRoot -Recurse -Force
}

if (Test-Path $appRoot) {
    Remove-Item -LiteralPath $appRoot -Recurse -Force
}

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name AgroCalc `
    --icon "$projectRoot\icon.ico" `
    "$projectRoot\main.py"

New-Item -ItemType Directory -Force -Path (Join-Path $appRoot "certs") | Out-Null
Copy-Item -LiteralPath (Join-Path $projectRoot "agrocalc.env.example") -Destination (Join-Path $appRoot "agrocalc.env.example") -Force
Copy-Item -LiteralPath (Join-Path $projectRoot "AWS_SETUP.md") -Destination (Join-Path $appRoot "AWS_SETUP.md") -Force
Copy-Item -LiteralPath (Join-Path $projectRoot "certs\global-bundle.pem") -Destination (Join-Path $appRoot "certs\global-bundle.pem") -Force

Write-Host ""
Write-Host "Build completed. Portable app folder:"
Write-Host $appRoot
