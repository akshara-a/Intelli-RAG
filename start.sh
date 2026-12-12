#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

if [ ! -f ".env" ]; then
  echo "Creating local environment file..."
  cp .env.example .env
fi

echo "Installing dependencies..."
.venv/bin/python -m pip install -e .

export PYTHONPATH=src
echo "Starting Intelli-RAG at http://127.0.0.1:8000"
exec .venv/bin/python -m uvicorn intellirag.main:app --reload
