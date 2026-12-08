# Stops backend and frontend.
#   powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
$root = Split-Path -Parent $PSScriptRoot
foreach ($name in "backend", "frontend") {
    $pidFile = Join-Path $root ".pids\$name.pid"
    if (Test-Path $pidFile) {
        $id = (Get-Content $pidFile).Trim()
        if ($id) { & taskkill.exe /PID $id /T /F 2>$null | Out-Null }
        Remove-Item $pidFile -ErrorAction SilentlyContinue
    }
}
# Safety net: stop whatever is still listening on our ports
foreach ($port in 8000, 5173) {
    Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        & taskkill.exe /PID $_.OwningProcess /T /F 2>$null | Out-Null
    }
}
Write-Host "LogisticsAI stopped."
