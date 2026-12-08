# One-time setup for Windows. Run from the project root:
#   powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Fail($msg) { Write-Host "`nERROR: $msg" -ForegroundColor Red; exit 1 }
function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

Step "Checking required tools"
try { $pyVer = (& python --version) 2>&1 } catch { Fail "Python not found. Install Python 3.10+ from https://www.python.org/downloads/ (tick 'Add python.exe to PATH')." }
Write-Host "  $pyVer"
try { $nodeVer = (& node --version) 2>&1 } catch { Fail "Node.js not found. Install the LTS version from https://nodejs.org/" }
Write-Host "  Node $nodeVer"
try { $npmVer = (& npm.cmd --version) 2>&1 } catch { Fail "npm not found (it ships with Node.js)." }
Write-Host "  npm $npmVer"
$mysqlUp = Test-NetConnection -ComputerName 127.0.0.1 -Port 3306 -InformationLevel Quiet -WarningAction SilentlyContinue
if ($mysqlUp) { Write-Host "  MySQL is reachable on port 3306" -ForegroundColor Green }
else { Write-Host "  WARNING: nothing is listening on port 3306. Install/start MySQL before running start.ps1 (see README)." -ForegroundColor Yellow }

Step "Creating Python virtual environment and installing backend packages"
$venvPy = Join-Path $root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) { & python -m venv (Join-Path $root "backend\.venv"); if ($LASTEXITCODE -ne 0) { Fail "Could not create the virtual environment." } }
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r (Join-Path $root "backend\requirements.txt")
if ($LASTEXITCODE -ne 0) { Fail "pip install failed. Read the error above." }

Step "Creating configuration files"
$envFile = Join-Path $root "backend\.env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $root "backend\.env.example") $envFile
    $secret = (& $venvPy -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
    (Get-Content $envFile -Raw) -replace "SECRET_KEY=.*", "SECRET_KEY=$secret" | Set-Content $envFile -NoNewline
    Write-Host "  Created backend\.env with a freshly generated SECRET_KEY"
} else { Write-Host "  backend\.env already exists (left unchanged)" }
$feEnv = Join-Path $root "frontend\.env"
if (-not (Test-Path $feEnv)) { Copy-Item (Join-Path $root "frontend\.env.example") $feEnv; Write-Host "  Created frontend\.env" }

Step "Installing frontend packages (this can take a few minutes)"
Push-Location (Join-Path $root "frontend")
& npm.cmd install --no-audit --no-fund
$npmExit = $LASTEXITCODE
Pop-Location
if ($npmExit -ne 0) { Fail "npm install failed. Read the error above." }

Write-Host "`nSetup finished." -ForegroundColor Green
Write-Host "NEXT: open backend\.env in Notepad and set MYSQL_PASSWORD (and GEMINI_API_KEY if you have one), then run:"
Write-Host "  powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1"
