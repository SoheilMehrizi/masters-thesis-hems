param([ValidateRange(1, 65535)][int]$Port = 8501)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
& .\.venv\Scripts\python.exe -m streamlit run src/hems_sim/ui/dashboard.py --server.address 127.0.0.1 --server.port $Port --server.headless true --browser.gatherUsageStats false
exit $LASTEXITCODE
