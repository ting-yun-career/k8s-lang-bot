#!/usr/bin/env bash
# Set up what is missing, then serve the API and the website on http://localhost:8080
set -euo pipefail
cd "$(dirname "$0")"

[ -f .env ] || cp .env.example .env

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -r backend/requirements.txt
fi

# Needs Node 22.12 or newer, only to build the website once.
if [ ! -d frontend/dist ]; then
  (cd frontend && npm ci && npm run build)
fi

cd backend
exec .venv/bin/uvicorn app.main:app --env-file ../.env --host 127.0.0.1 --port 8080
