param([int]$Port = 8012)
$ErrorActionPreference = "Stop"
$scanofyRoot = Split-Path -Parent $PSScriptRoot
$scanofyPython = Join-Path $scanofyRoot "be\.venv\Scripts\python.exe"
$scanofyAppDir = Join-Path $scanofyRoot "ai\serve"
& $scanofyPython -m uvicorn vintern_cpu_server:app --app-dir $scanofyAppDir --host 127.0.0.1 --port $Port --workers 1
