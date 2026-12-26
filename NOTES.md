# Archon SQL — Project Notes

## What It Does
**Archon SQL** is a **100% local, single-process Self-Healing SQL & Data Analytics Copilot**. It converts natural-language questions into validated SQL, automatically catches and repairs syntax, schema, or guardrail errors, and returns verified answers, data tables, and interactive Plotly charts in a Streamlit web app.

---

## Architecture & Key Modules
- **UI (`src/app.py`, `src/ui/`)**: Streamlit app (`sidebar.py`, `chat_panel.py`, `results_table.py`, `chart_renderer.py`, `sql_trace.py`).
- **Orchestrator (`src/agents/graph.py`)**: LangGraph state machine (`ArchonState` in `src/agents/state.py`) coordinating planning, SQL generation, validation/execution, self-healing, synthesis, and audit logging.
- **Agents (`src/agents/`)**:
  - `planner.py`: Identifies user intent and relevant/allowed tables via schema introspection.
  - `sql_generator.py`: Generates dialect-specific SQL from the plan and schema.
  - `error_healer.py`: Repairs failed SQL using error feedback and schema context.
  - `synthesizer.py`: Produces the final natural-language summary and chart/table metadata.
- **Guardrails (`src/core/guardrails.py`)**: `sqlglot` AST validation enforcing read-only queries, table allowlists, and row limits.
- **Database (`src/db/`)**: `connector.py` (SQLite/DuckDB execution), `introspector.py` (live schema discovery), `query_log.py` (audit logging to `data/audit.db`).
- **LLM (`src/llm/client.py`, `src/llm/prompts/`)**: Provider-agnostic LLM wrapper (Gemini, OpenAI, OpenRouter) with markdown prompt templates.
- **Config & Data (`config/settings.py`, `db/init/`, `data/`)**: Pydantic settings loaded from `.env`, SQLite/DuckDB seed scripts, and local database files (`archon.db`, `archon.duckdb`, `audit.db`).

---

## Execution Flow
```text
User Question
   │
   ▼
[plan] ──► [generate] ──► [validate_and_execute]
                                 │
          ┌──────────────────────┼──────────────────────┐
          ▼                      ▼                      ▼
     (success)             (error / retry)       (max retries hit)
          │                      │                      │
          ▼                      ▼                      ▼
    [synthesize]              [heal] ──► (loop)  [finalize_failure]
          │                                             │
          └──────────────────────┬──────────────────────┘
                                 ▼
                            [audit_log] ──► END
```

1. **Plan**: Introspects the database schema and selects relevant/allowed tables.
2. **Generate**: Produces the initial SQL query.
3. **Validate & Execute**: Parses SQL via `sqlglot` guardrails, then runs it against the local DB.
4. **Heal (if needed)**: On guardrail/execution error (or empty result retry), `error_healer` rewrites the SQL and loops back to `validate_and_execute` up to `max_heal_attempts`.
5. **Synthesize / Finalize**: Formats the answer + chart/table data (or reports failure), logs the run to `audit.db`, and renders in Streamlit.

---

## How to Start the App

### One-Command Start (Windows)
```powershell
.\start.bat
```
*(Automatically checks Python 3.11+, creates `.venv`, installs dependencies, copies `.env`, seeds the database, and launches Streamlit at **http://127.0.0.1:8501**.)*

### Manual / macOS / Linux Setup

### 1. First-Time Setup
```bash
# macOS / Linux / Git Bash (Windows)
chmod +x scripts/setup.sh scripts/run.sh
./scripts/setup.sh
```
*(Creates `.venv`, installs `requirements.txt`, copies `.env.example` → `.env`, and seeds local databases via `scripts/bootstrap_db.py`.)*

### 2. Configure API Key
Edit `.env` and set at least one LLM provider key:
```env
GEMINI_API_KEY=...
# or OPENAI_API_KEY=...
```

### 3. Run the App
```bash
./scripts/run.sh
# or: make run
```
Opens the Streamlit copilot at **http://127.0.0.1:8501**.

### 4. Run Tests
```bash
source .venv/bin/activate
pytest -v
# or: make test
```
### Others:
```
.venv\Scripts\streamlit.exe run src\app.py --server.address 127.0.0.1 --server.port 8501
```
