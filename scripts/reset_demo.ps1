#requires -Version 5.1
<#
.SYNOPSIS
    Reset the demo: remove the MySQL volume, then start a clean container.
.DESCRIPTION
    WARNING: docker compose down -v permanently deletes every row in
    payment_db and edu_dw. Use it only to start a demo from scratch, never
    between the two runs that prove idempotency.
.EXAMPLE
    .\scripts\reset_demo.ps1
.EXAMPLE
    .\scripts\reset_demo.ps1 -Force
#>
[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not $Force) {
    Write-Warning "This deletes the MySQL volume: all payment_db and edu_dw data will be lost."
    $answer = Read-Host "Type RESET to continue"
    if ($answer -ne "RESET") {
        Write-Host "Aborted. No data was deleted."
        exit 1
    }
}

Push-Location $repoRoot
try {
    Write-Host "[docker] Removing container and volume (docker compose down -v) ..."
    docker compose down -v
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose down failed with exit code $LASTEXITCODE"
    }

    Write-Host "[docker] Starting clean MySQL (docker compose up -d --wait) ..."
    docker compose up -d --wait
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose up failed with exit code $LASTEXITCODE"
    }

    Write-Host "[docker] Demo data reset. Run .\scripts\run_demo.ps1 next."
    exit 0
}
finally {
    Pop-Location
}
