#!/bin/sh
if ! uv run alembic upgrade head; then
    echo "WARN: migrations failed, starting anyway for debugging"
fi
exec /app/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
