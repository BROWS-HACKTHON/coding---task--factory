<#
.SYNOPSIS
    Validate generated Harbor task packages with Harbor NOP and Oracle agents.
#>
param(
    [string]$TaskFilter = "",
    [switch]$NoHarbor
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    $argsList = @("-m", "task_factory.cli", "validate")
    if ($NoHarbor) { $argsList += "--no-harbor" } else { $argsList += "--harbor" }
    if ($TaskFilter) { $argsList += @("--task", $TaskFilter) }

    Write-Host "Running: python $($argsList -join ' ')" -ForegroundColor Cyan
    python @argsList
    python -m task_factory.cli report
}
finally {
    Pop-Location
}
