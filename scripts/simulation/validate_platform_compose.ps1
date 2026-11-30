param([ValidateRange(1,65535)][int]$Port = 18510)

$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$name = 'hems-compose-test-' + [Guid]::NewGuid().ToString('N').Substring(0, 10)
$env:HEMS_PLATFORM_PORT = "$Port"
$secretPath = Join-Path (Get-Location).Path ".build-tmp/$name"
$env:HEMS_PLATFORM_SECRET_DIR = $secretPath
New-Item -Path $secretPath -ItemType Directory -Force | Out-Null
$token = [Guid]::NewGuid().ToString('N')
$common = @('-p', $name, '-f', 'environments/platform/compose.yml')
try {
    [IO.File]::WriteAllText((Join-Path $secretPath 'database_password'), [Guid]::NewGuid().ToString('N'))
    [IO.File]::WriteAllText((Join-Path $secretPath 'runtime_password'), [Guid]::NewGuid().ToString('N'))
    [IO.File]::WriteAllText((Join-Path $secretPath 'access_token'), $token)
    docker compose @common up --build -d --wait --wait-timeout 120
    if ($LASTEXITCODE -ne 0) { throw 'Compose deployment failed' }
    $url = "http://127.0.0.1:$Port"
    if ((Invoke-WebRequest -UseBasicParsing "$url/dashboard/").Content -notmatch '/dashboard/assets/') {
        throw 'React build is unavailable at the configured path'
    }
    $headers = @{ Authorization = "Bearer $token"; 'Idempotency-Key' = [Guid]::NewGuid().ToString('N') }
    $run = Invoke-RestMethod "$url/runs" -Method Post -Body '{"require_approval":true}' -ContentType 'application/json' -Headers $headers
    $runUrl = "$url/runs/$($run.id)"
    if ((Invoke-WebRequest -UseBasicParsing "$url/dashboard/house.jpg").StatusCode -ne 200) {
        throw 'House illustration is unavailable'
    }
    $listing = Invoke-RestMethod "$url/runs" -Headers $headers
    if ($run.id -notin $listing.runs.id) { throw 'Queued run missing from run list' }
    $validated = Invoke-RestMethod "$url/runs/validate" -Method Post -Body '{}' -ContentType 'application/json' -Headers $headers
    if (-not $validated.valid) { throw 'Manifest validation failed' }
    $manifest = Invoke-RestMethod "$runUrl/manifest" -Headers $headers
    if ($manifest.fixture -ne 'isolated_ev_v1') { throw 'Manifest export mismatch' }

    function Wait-RunState($expected) {
        for ($attempt = 0; $attempt -lt 45; $attempt++) {
            $current = Invoke-RestMethod $runUrl -Headers $headers
            if ($current.state -eq $expected) { return $current }
            if ($current.state -in @('failed', 'cancelled')) { throw "Unexpected run state $($current.state): $($current.result.error_type)" }
            Start-Sleep -Seconds 1
        }
        throw "Run did not reach $expected"
    }
    Wait-RunState 'awaiting_approval' | Out-Null
    docker compose @common restart worker
    if ($LASTEXITCODE -ne 0) { throw 'Worker restart failed' }
    Invoke-RestMethod "$runUrl/approve" -Method Post -Headers $headers | Out-Null
    $finished = Wait-RunState 'completed'
    if (-not $finished.result.verified_ev_fixture) { throw 'CityLearn verification failed' }
    $events = (Invoke-WebRequest -UseBasicParsing "$runUrl/events" -Headers $headers).Content
    if ($events -notmatch 'event: run' -or $events -notmatch 'completed') {
        throw 'Completed run event stream failed'
    }
    Write-Output 'PASS pinned Compose startup, dashboard assets, durable approval, worker restart and verified EV execution'
} finally {
    docker compose @common down --volumes --rmi local
    foreach ($filename in @('database_password', 'runtime_password', 'access_token')) {
        $file = Join-Path $secretPath $filename
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
    Remove-Item -LiteralPath $secretPath
}

