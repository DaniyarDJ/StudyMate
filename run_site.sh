#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

if [ -d ".venv" ]; then
  source .venv/bin/activate
fi

if [ -z "${GEMINI_API_KEY:-}" ] && [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

export FLASK_APP=app.py
exec flask run --host=127.0.0.1 --port=5001 --debug

