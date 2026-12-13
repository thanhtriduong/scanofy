# Runs MinerU, PaddleOCR, Vintern and Chandra on the locked text8 pilot, one model service at a time.
# Vintern's cap is raised to 2048 tokens: every Vintern failure in the v2 diagnostic was a 512-token truncation.
param(
  [string]$Manifest = "ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v7-text-smoke.json",
  [string]$Lock = "ai/evaluation_runs/gt-protocol-v7-20261209/text8/ground-truth-lock.json",
  [string]$Output = "ai/evaluation_runs/pilot-text8-4engines",
  [int]$Timeout = 2400
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root "be\.venv\Scripts\python.exe"
New-Item -ItemType Directory -Force $Output | Out-Null
$log = Join-Path $Output "runner.log"
function Write-Log($text) { "$(Get-Date -Format s) $text" | Tee-Object -FilePath $log -Append }
function Wait-Http($url, $seconds) {
  $deadline = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $deadline) {
    try { Invoke-RestMethod $url -TimeoutSec 5 | Out-Null; return } catch { Start-Sleep 5 }
  }
  throw "Service did not answer at $url"
}
$env:VISION_MAX_TOKENS = "2048"

Write-Log "MinerU + PaddleOCR"
& $py -m ai.evaluation run --manifest $Manifest --lock $Lock --output "$Output/mineru-paddle" --engines mineru paddleocr --paddle-deskew off --timeout $Timeout 2>&1 | Tee-Object -FilePath $log -Append

Write-Log "PaddleOCR PP-OCRv5"
$env:PADDLEOCR_OCR_VERSION = "PP-OCRv5"
& $py -m ai.evaluation run --manifest $Manifest --lock $Lock --output "$Output/paddle-v5" --engines paddleocr --paddle-deskew off --timeout $Timeout 2>&1 | Tee-Object -FilePath $log -Append
Remove-Item Env:PADDLEOCR_OCR_VERSION

Write-Log "Vintern"
$env:VINTERN_CPU_MAX_TOKENS = "2048"; $env:VINTERN_CPU_TIMEOUT_SECONDS = "1800"; $env:VINTERN_CPU_THREADS = "8"
$vintern = Start-Process $py -ArgumentList "-m","uvicorn","vintern_cpu_server:app","--app-dir","ai\serve","--host","127.0.0.1","--port","8012","--workers","1" -PassThru -WindowStyle Hidden -RedirectStandardError "$Output/vintern-service.log"
try {
  Wait-Http "http://127.0.0.1:8012/health" 600
  $env:VINTERN_ENABLED = "true"; $env:VINTERN_BASE_URL = "http://127.0.0.1:8012/v1"; $env:VINTERN_MODEL = "vintern"
  & $py -m ai.evaluation run --manifest $Manifest --lock $Lock --output "$Output/vintern" --engines vintern --timeout $Timeout 2>&1 | Tee-Object -FilePath $log -Append
} finally { Stop-Process -Id $vintern.Id -Force -ErrorAction SilentlyContinue }

Write-Log "Chandra"
$chandra = Start-Process $py -ArgumentList "ai/serve/chandra_cpu_launcher.py","--port","8011","--threads","8","--context","8192","--tokens","2048","--image-tokens","2048" -PassThru -WindowStyle Hidden -RedirectStandardError "$Output/chandra-service.log"
try {
  Wait-Http "http://127.0.0.1:8011/v1/models" 600
  $env:CHANDRA_ENABLED = "true"; $env:CHANDRA_BASE_URL = "http://127.0.0.1:8011/v1"; $env:CHANDRA_MODEL = "chandra-ocr-2-q4-k-m"
  & $py -m ai.evaluation run --manifest $Manifest --lock $Lock --output "$Output/chandra" --engines chandra --timeout $Timeout 2>&1 | Tee-Object -FilePath $log -Append
} finally {
  Get-CimInstance Win32_Process -Filter "ParentProcessId=$($chandra.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Stop-Process -Id $chandra.Id -Force -ErrorAction SilentlyContinue
}
Write-Log "Done"
