# From print-tracking-system folder: starts API + static frontend + seeds sample logs.
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$venvPy = Join-Path $Backend ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPy)) {
    Write-Host "Run backend\run-dev.ps1 once to create .venv, or:" -ForegroundColor Yellow
    Write-Host "  cd backend" -ForegroundColor Yellow
    Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File .\run-dev.ps1" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path (Join-Path $Backend ".env"))) {
    Copy-Item (Join-Path $Backend "env.local.sqlite") (Join-Path $Backend ".env")
}

Write-Host "Starting API on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$api = Start-Process -FilePath $venvPy -ArgumentList @(
    "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"
) -WorkingDirectory $Backend -PassThru -WindowStyle Hidden

Start-Sleep -Seconds 2

Write-Host "Seeding demo logs ..." -ForegroundColor Cyan
& $venvPy (Join-Path $Backend "seed_demo.py") "http://127.0.0.1:8000"
if ($LASTEXITCODE -ne 0) {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
    exit 1
}

Write-Host "Starting frontend at http://127.0.0.1:5500 ..." -ForegroundColor Cyan
$fe = Start-Process -FilePath $venvPy -ArgumentList @("-m", "http.server", "5500") -WorkingDirectory $Frontend -PassThru -WindowStyle Hidden

Write-Host ""
Write-Host "Done. Open the dashboard:" -ForegroundColor Green
Write-Host "  http://127.0.0.1:5500/" -ForegroundColor White
Write-Host "In the page, set Backend API URL to: http://127.0.0.1:8000  then Save (or it may load from config.js)." -ForegroundColor Gray
Write-Host ""
Write-Host "API docs: http://127.0.0.1:8000/docs" -ForegroundColor Gray
Write-Host "Stop: Stop-Process -Id $($api.Id),$($fe.Id) -Force" -ForegroundColor DarkGray
