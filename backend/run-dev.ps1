# Run from this folder (backend). No Activate.ps1, no global pip.
# Usage:  powershell -NoProfile -ExecutionPolicy Bypass -File .\run-dev.ps1
$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
Set-Location $Root

$venvPy = Join-Path $Root ".venv\\Scripts\\python.exe"
$venvDir = Join-Path $Root ".venv"

function Test-VenvOk {
    return (Test-Path $venvPy)
}

if (-not (Test-VenvOk)) {
    if (Test-Path $venvDir) {
        Write-Host "Removing incomplete .venv ..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force $venvDir
    }

    Write-Host "Creating .venv (needs Python 3.10+) ..." -ForegroundColor Cyan
    $created = $false

    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "SilentlyContinue"

    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($ver in @("3.12", "3.11", "3.10")) {
            $null = & py "-$ver" -m venv $venvDir 2>&1
            if (Test-VenvOk) { $created = $true; break }
            if (Test-Path $venvDir) { Remove-Item -Recurse -Force $venvDir }
        }

        if (-not $created) {
            $null = & py -3 -m venv $venvDir 2>&1
            if (Test-VenvOk) { $created = $true }
            elseif (Test-Path $venvDir) { Remove-Item -Recurse -Force $venvDir }
        }
    }

    $ErrorActionPreference = $prevEap

    if (-not $created) {
        if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
            Write-Host "ERROR: No 'py' or 'python' on PATH. Install Python 3.10+ and enable the py launcher / Add to PATH." -ForegroundColor Red
            exit 1
        }

        try {
            & python -m venv $venvDir
        } catch {
            Write-Host "ERROR: python -m venv failed: $_" -ForegroundColor Red
            exit 1
        }

        if (-not (Test-VenvOk)) {
            Write-Host "ERROR: Could not create .venv. Delete .venv and install a working Python 3.10+." -ForegroundColor Red
            exit 1
        }
    }
}

if (-not (Test-Path (Join-Path $Root ".env"))) {
    Copy-Item (Join-Path $Root "env.local.sqlite") (Join-Path $Root ".env")
    Write-Host "Created .env from env.local.sqlite (SQLite; no local PostgreSQL required)." -ForegroundColor Cyan
}

Write-Host "Using: $venvPy" -ForegroundColor Green
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r (Join-Path $Root "requirements.txt")

# Use 127.0.0.1 so the URL works in the browser (0.0.0.0 is listen-only).
Write-Host "Open in your browser: http://127.0.0.1:8000/ (not http://0.0.0.0:8000)" -ForegroundColor Green
& $venvPy -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
