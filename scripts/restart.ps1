# Restarts backend and frontend.
#   powershell -ExecutionPolicy Bypass -File .\scripts\restart.ps1
& (Join-Path $PSScriptRoot "stop.ps1")
Start-Sleep -Seconds 2
& (Join-Path $PSScriptRoot "start.ps1")
