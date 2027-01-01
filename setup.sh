#!/usr/bin/env bash
# One-time setup: creates a virtual environment, installs packages, creates .env
set -e
cd "$(dirname "$0")"
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
echo "Done. Fill in .env, then: source venv/bin/activate && python3 run.py"
