#requires -Version 5.1
<#
.SYNOPSIS
    Start MySQL (unless -SkipDocker) and run the ETL pipeline.
.DESCRIPTION
    One command for the course demo. Exit code is the pipeline exit code
    (0 = success, 1 = ETL failure).
.EXAMPLE
    .\scripts\run_demo.ps1
.EXAMPLE
    .\scripts\run_demo.ps1 -RunTwice
    Runs the pipeline twice to demonstrate idempotency (second run inserts 0).
#>
[CmdletBinding()]
param(
    [string]$Config = "config/etl.yaml",
    [switch]$SkipDocker,
    [switch]$RunTwice
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    if (-not $SkipDocker) {
        Write-Host "[docker] Starting MySQL (docker compose up -d --wait) ..."
        docker compose up -d --wait
        if ($LASTEXITCODE -ne 0) {
            throw "docker compose up failed with exit code $LASTEXITCODE"
        }
    }

    $runs = if ($RunTwice) { 2 } else { 1 }
    for ($i = 1; $i -le $runs; $i++) {
        Write-Host "[etl] Run $i/$runs : python -m etl run --config $Config"
        python -m etl run --config $Config
        $code = $LASTEXITCODE
        if ($code -ne 0) {
            Write-Warning "ETL run $i failed with exit code $code. See artifacts\run_<batch_id>\etl.log"
            exit $code
        }
    }

    Write-Host "[etl] Demo finished successfully."
    exit 0
}
finally {
    Pop-Location
}
