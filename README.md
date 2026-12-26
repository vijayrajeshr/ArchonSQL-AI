<img width="1505" height="807" alt="ARCHONSQL-TITLE" src="https://github.com/user-attachments/assets/7ab64753-8c64-49a9-aa18-3010a86adb2e" />


**Archon SQL** is a **Self-Healing SQL & Data Analytics Copilot** designed for 100% local, single-process execution. It translates natural-language questions into validated SQL, catches syntax, schema, and guardrail errors automatically, and self-heals failed queries before returning verified insights, tables, and interactive Plotly charts inside a Streamlit web app.

## Prerequisites
- Python 3.11+
- bash (macOS/Linux, or Git Bash/WSL on Windows)

## Quick Start (Local)

### One-Command Start (Windows)
```powershell
.\start.bat
```
*(Automatically checks Python 3.11+, creates `.venv`, installs dependencies, copies `.env`, seeds the database, and launches Streamlit at `http://127.0.0.1:8501`.)*

### macOS / Linux / Git Bash
```bash
# 1. Run local setup (creates .venv, installs deps, copies .env, seeds DB)
chmod +x scripts/setup.sh scripts/run.sh
./scripts/setup.sh

# 2. Add your API key in .env
#    GEMINI_API_KEY=... or OPENAI_API_KEY=...

# 3. Run the Streamlit copilot locally
./scripts/run.sh
```

## Using Make (Optional)

```bash
make setup   # Create venv, install dependencies, initialize .env, seed DB
make run     # Start the local Streamlit copilot on http://127.0.0.1:8501
make test    # Run pytest unit tests
make clean   # Remove virtual environment, caches, and local DB files
```

## Running Tests

```bash
source .venv/bin/activate
pytest -v
```
