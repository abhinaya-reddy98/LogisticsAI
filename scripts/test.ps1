# Runs the automated backend tests (uses a separate database called logisticsai_test).
#   powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1
$root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $root "backend")
& (Join-Path $root "backend\.venv\Scripts\python.exe") -m pytest -q
$code = $LASTEXITCODE
Pop-Location
exit $code
