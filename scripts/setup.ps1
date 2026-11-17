$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
& (Join-Path $projectRoot 'scripts/setup/setup.ps1') @args
exit $LASTEXITCODE
