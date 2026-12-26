#!/usr/bin/env bash
set -euo pipefail

if [ ! -d ".venv" ]; then
  bash scripts/setup.sh
fi

# shellcheck disable=SC1091
source .venv/bin/activate
streamlit run src/app.py --server.address 127.0.0.1 --server.port 8501
