param(
    [ValidateRange(1,65535)][int]$Port = 8510,
    [string]$Dependencies = '.build-tmp/platform-deps',
    [string]$GraphDependencies = '.build-tmp/platform-graph'
)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if (-not $env:HEMS_PLATFORM_DSN -or -not $env:HEMS_PLATFORM_TOKEN) {
    throw 'Set the runtime database DSN and platform access token before starting.'
}
$env:PYTHONPATH = (Resolve-Path $Dependencies).Path
$env:PYTHONPATH += [IO.Path]::PathSeparator + (Resolve-Path $GraphDependencies).Path
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$worker = Start-Process -FilePath $python -ArgumentList @('-m','hems_sim.platform.worker') -WindowStyle Hidden -PassThru
try {
    & $python -m uvicorn hems_sim.platform.api:configured_app --factory --host 127.0.0.1 --port $Port
    exit $LASTEXITCODE
} finally {
    if (-not $worker.HasExited) { Stop-Process -Id $worker.Id }
}
