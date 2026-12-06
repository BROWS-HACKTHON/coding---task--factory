<#
.SYNOPSIS
    Run the full Coding Task Factory pipeline (Stages 1-9).
#>
param(
    [switch]$SkipHarbor,
    [switch]$FullSuite,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    $argsList = @("-m", "task_factory.cli", "run-all")
    if ($SkipHarbor) { $argsList += "--no-harbor" } else { $argsList += "--harbor" }
    if ($FullSuite) { $argsList += "--full-suite" }
    if ($DryRun) { $argsList += "--dry-run" }

    Write-Host "Running: python $($argsList -join ' ')" -ForegroundColor Cyan
    python @argsList
}
finally {
    Pop-Location
}
