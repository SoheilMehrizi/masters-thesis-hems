$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
& (Join-Path $projectRoot 'scripts/ui/start_dashboard.ps1') @args
exit $LASTEXITCODE
