<#
.SYNOPSIS
    Set up the Coding Task Factory environment and verify prerequisites.
#>
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    Write-Host "Checking Python, Git, Docker, and Harbor..." -ForegroundColor Cyan
    python --version
    git --version
    docker --version
    harbor --version

    Write-Host "Installing coding-task-factory in editable mode..." -ForegroundColor Cyan
    python -m pip install --no-deps -e .

    Write-Host "Running factory unit tests..." -ForegroundColor Cyan
    python -m pytest tests/

    Write-Host "Setup complete." -ForegroundColor Green
}
finally {
    Pop-Location
}
