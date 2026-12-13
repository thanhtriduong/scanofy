# Start the local Chandra OCR 2 (Q4 GGUF) service on CPU for the backend (CHANDRA_BASE_URL=http://127.0.0.1:8011/v1).
param([int]$Port = 8011, [int]$Threads = 4)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "be\.venv\Scripts\python.exe"
$proc = Start-Process $python -ArgumentList "ai\serve\chandra_cpu_launcher.py", "--port", $Port, "--threads", $Threads, "--context", "8192", "--tokens", "2048" -WorkingDirectory $root -PassThru -NoNewWindow
# Below-normal priority keeps the laptop responsive while a page is being read.
Start-Sleep -Seconds 3
Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $proc.Id -or $_.ProcessId -eq $proc.Id } | ForEach-Object { (Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).PriorityClass = "BelowNormal" }
Write-Host "Chandra starting on http://127.0.0.1:$Port/v1 (Ctrl+C to stop)"
Wait-Process -Id $proc.Id
