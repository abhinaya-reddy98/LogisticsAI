# Starts backend (port 8000) and frontend (port 5173) in the background.
#   powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root "backend\.venv\Scripts\python.exe"
function Fail($msg) { Write-Host "`nERROR: $msg" -ForegroundColor Red; exit 1 }

if (-not (Test-Path $py)) { Fail "Run setup first:  powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1" }
if (-not (Test-Path (Join-Path $root "backend\.env"))) { Fail "backend\.env is missing. Run setup.ps1 first." }
if (-not (Test-Path (Join-Path $root "frontend\node_modules"))) { Fail "Frontend packages missing. Run setup.ps1 first." }
foreach ($port in 8000, 5173) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        Fail "Port $port is already in use. Run .\scripts\stop.ps1 first (or close the program using it)."
    }
}
New-Item -ItemType Directory -Force -Path (Join-Path $root "logs"), (Join-Path $root ".pids") | Out-Null

Write-Host "Starting backend..."
$be = Start-Process -FilePath $py -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "backend") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $root "logs\backend.out.log") -RedirectStandardError (Join-Path $root "logs\backend.err.log")
$be.Id | Set-Content (Join-Path $root ".pids\backend.pid")

$ok = $false
for ($i = 0; $i -lt 45; $i++) {
    Start-Sleep -Seconds 1
    if ($be.HasExited) { break }
    try { Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/health" -UseBasicParsing -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { }
}
if (-not $ok) {
    Write-Host "`nBackend did not start. Last log lines:" -ForegroundColor Red
    Get-Content (Join-Path $root "logs\backend.err.log") -Tail 15 -ErrorAction SilentlyContinue
    & (Join-Path $PSScriptRoot "stop.ps1") | Out-Null
    Fail "Fix the problem above (usually MYSQL_PASSWORD or MySQL not running in backend\.env) and start again."
}
Write-Host "  Backend is up." -ForegroundColor Green

Write-Host "Starting frontend..."
$fe = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory (Join-Path $root "frontend") -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $root "logs\frontend.out.log") -RedirectStandardError (Join-Path $root "logs\frontend.err.log")
$fe.Id | Set-Content (Join-Path $root ".pids\frontend.pid")
$ok = $false
for ($i = 0; $i -lt 45; $i++) {
    Start-Sleep -Seconds 1
    try { Invoke-WebRequest -Uri "http://localhost:5173" -UseBasicParsing -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { }
}
if (-not $ok) { Fail "Frontend did not start. See logs\frontend.err.log" }

Write-Host "`nLogisticsAI is running:" -ForegroundColor Green
Write-Host "  App:      http://localhost:5173"
Write-Host "  API docs: http://127.0.0.1:8000/docs"
Write-Host "  Demo login: demo@logisticsai.com / Demo@12345"
Write-Host "  Logs: .\logs\   Stop with: .\scripts\stop.ps1"
