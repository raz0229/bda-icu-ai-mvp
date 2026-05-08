#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../app"
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MONGO_URI="${MONGO_URI:-mongodb://localhost:27017}"
export MONGO_DB="${MONGO_DB:-icu_mvp}"
python run.py
