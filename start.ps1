$ErrorActionPreference = "Stop"

# 1. Verify Python 3.11+
python -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11+ is required'"

# 2. Create .venv & install dependencies if missing
if (-not (Test-Path ".venv")) {
    Write-Host "[1/4] Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    Write-Host "[2/4] Installing dependencies..." -ForegroundColor Cyan
    & .\.venv\Scripts\python.exe -m pip install --upgrade pip
    & .\.venv\Scripts\pip.exe install -r requirements.txt
} else {
    Write-Host "[1/4] Virtual environment found." -ForegroundColor Green
}

# 3. Initialize .env if missing
if (-not (Test-Path ".env")) {
    Write-Host "[3/4] Creating .env from .env.example..." -ForegroundColor Cyan
    Copy-Item ".env.example" ".env"
    Write-Host "WARNING: Add your GEMINI_API_KEY or OPENAI_API_KEY in .env before querying." -ForegroundColor Yellow
}

# 4. Bootstrap local databases if missing
if (-not (Test-Path "data\archon.db")) {
    Write-Host "[4/4] Bootstrapping local databases..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path "data" | Out-Null
    & .\.venv\Scripts\python.exe scripts\bootstrap_db.py
}

# 5. Launch Streamlit
Write-Host "Starting Archon SQL at http://127.0.0.1:8501 ..." -ForegroundColor Green
& .\.venv\Scripts\streamlit.exe run src\app.py --server.address 127.0.0.1 --server.port 8501
