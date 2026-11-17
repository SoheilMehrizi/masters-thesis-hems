param([int]$Port = 8768)
$projectDirectory = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$pythonExecutable = Join-Path $projectDirectory '.venv\Scripts\python.exe'
Write-Host "Project: http://127.0.0.1:$Port/site/index.html"
Write-Host "Library: http://127.0.0.1:$Port/site/literature/index.html"
Write-Host 'Legacy preview URLs redirect to their canonical locations.'
Write-Host 'Keep this terminal open. Press Ctrl+C to stop.'
& $pythonExecutable -u (Join-Path $projectDirectory 'agent/lib/preview_server.py') --port $Port
