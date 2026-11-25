param(
    [string]$Dependencies = '.build-tmp/platform-deps',
    [string]$GraphDependencies = '.build-tmp/platform-graph',
    [string]$Browser
)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$previousPythonPath = $env:PYTHONPATH
$previousDsn = $env:HEMS_PLATFORM_DSN
$previousBrowser = $env:HEMS_PLATFORM_BROWSER
$env:PYTHONPATH = (Resolve-Path $Dependencies).Path
$env:PYTHONPATH += [IO.Path]::PathSeparator + (Resolve-Path $GraphDependencies).Path
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
if ($Browser) {
    $env:HEMS_PLATFORM_BROWSER = (Resolve-Path $Browser).Path
    $env:PYTHONPATH += [IO.Path]::PathSeparator + (Resolve-Path '.build-tmp/platform-browser').Path
}
$name = 'hems-p7-test-' + [Guid]::NewGuid().ToString('N').Substring(0, 10)
$password = [Guid]::NewGuid().ToString('N')
$image = 'postgres:16.8-alpine@sha256:3b057e1c2c6dfee60a30950096f3fab33be141dbb0fdd7af3d477083de94166c'
try {
    $container = docker run --pull never --rm -d --name $name -e "POSTGRES_PASSWORD=$password" -p '127.0.0.1::5432' $image
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $mapping = docker port $name 5432/tcp | Select-Object -First 1
    $port = ($mapping -split ':')[-1]
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        docker exec $name pg_isready -h 127.0.0.1 -U postgres *> $null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'PostgreSQL did not become ready' }
    $env:HEMS_PLATFORM_DSN = "postgresql://postgres:${password}@127.0.0.1:${port}/postgres"
    & .\.venv\Scripts\python.exe scripts/simulation/validate_platform_queue.py
    exit $LASTEXITCODE
} finally {
    if ($container) { docker rm -f $name > $null }
    $env:PYTHONPATH = $previousPythonPath
    $env:HEMS_PLATFORM_DSN = $previousDsn
    $env:HEMS_PLATFORM_BROWSER = $previousBrowser
}
