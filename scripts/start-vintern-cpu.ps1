# Start the local Vintern-1B v3.5 service on CPU for the backend (VINTERN_BASE_URL=http://127.0.0.1:8012/v1).
param([int]$Port = 8012, [int]$Threads = 4)
$ErrorActionPreference = "Stop"
$scanofyRoot = Split-Path -Parent $PSScriptRoot
$scanofyPython = Join-Path $scanofyRoot "be\.venv\Scripts\python.exe"
$scanofyAppDir = Join-Path $scanofyRoot "ai\serve"
$env:VINTERN_CPU_THREADS = "$Threads"
if (-not $env:VINTERN_CPU_MAX_TOKENS) { $env:VINTERN_CPU_MAX_TOKENS = "2048" }
if (-not $env:VINTERN_CPU_TIMEOUT_SECONDS) { $env:VINTERN_CPU_TIMEOUT_SECONDS = "1800" }
$proc = Start-Process $scanofyPython -ArgumentList "-m", "uvicorn", "vintern_cpu_server:app", "--app-dir", $scanofyAppDir, "--host", "127.0.0.1", "--port", $Port, "--workers", "1" -PassThru -NoNewWindow
# Below-normal priority keeps the laptop responsive while a page is being read.
$proc.PriorityClass = "BelowNormal"
Write-Host "Vintern starting on http://127.0.0.1:$Port/v1 (Ctrl+C to stop)"
Wait-Process -Id $proc.Id
