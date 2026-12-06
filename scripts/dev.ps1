#requires -Version 5.1
<#
.SYNOPSIS
  Windows-friendly equivalent of the Makefile targets.

.EXAMPLES
  .\scripts\dev.ps1 up
  .\scripts\dev.ps1 health
  .\scripts\dev.ps1 test
#>
param(
  [Parameter(Position = 0)]
  [ValidateSet('help', 'env', 'up', 'down', 'reset', 'logs', 'ps', 'health', 'test', 'eval')]
  [string]$Action = 'help'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Show-Help {
  Write-Host 'Usage: .\scripts\dev.ps1 <action>'
  Write-Host '  up      copy .env if missing, build and start, then health check'
  Write-Host '  down    stop and remove containers (keeps volumes)'
  Write-Host '  reset   stop and remove containers AND volumes (wipes data)'
  Write-Host '  logs    follow logs'
  Write-Host '  ps      list containers'
  Write-Host '  health  call gateway /health and /clock'
  Write-Host '  test    run unit tests'
  Write-Host '  eval    ask every eval question through the running stack and write EVALUATION.md'
}

function Ensure-Env {
  $envFile = Join-Path $root '.env'
  if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath (Join-Path $root '.env.example') -Destination $envFile
    Write-Host 'created .env from .env.example'
  } else {
    Write-Host '.env already exists'
  }
}

Push-Location $root
try {
  switch ($Action) {
    'help'   { Show-Help }
    'env'    { Ensure-Env }
    'up'     { Ensure-Env; docker compose up -d --build; Start-Sleep -Seconds 5; & $PSCommandPath health }
    'down'   { docker compose down }
    'reset'  { docker compose down -v }
    'logs'   { docker compose logs -f }
    'ps'     { docker compose ps }
    'health' {
      (Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:8080/health').Content
      (Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:8080/clock').Content
    }
    'test'   { python -m pytest tests/unit -q }
    'eval'   { python eval/run_eval.py --synthesize }
  }
} finally {
  Pop-Location
}
