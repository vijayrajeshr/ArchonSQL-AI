#!/usr/bin/env bash
set -euo pipefail

python3 -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ required"'

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f ".env" ]; then
  cp .env.example .env
fi

mkdir -p data
python scripts/bootstrap_db.py
echo "Archon SQL setup complete."
