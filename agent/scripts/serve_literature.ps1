$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
& (Join-Path $projectRoot 'agent/scripts/preview/serve_literature.ps1') @args
exit $LASTEXITCODE
