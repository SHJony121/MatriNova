#!/bin/sh
set -eu

# Default CORS allows browser requests from any Vercel/local origin when not overridden.
# Tighten both variables in Hugging Face Space Secrets after Vercel gives your final URL.
export ANEMIA_ORIGINS="${ANEMIA_ORIGINS:-*}"
export ENGINE_ORIGINS="${ENGINE_ORIGINS:-*}"

mkdir -p /tmp/nginx_body /tmp/nginx_proxy /tmp/nginx_fastcgi /tmp/nginx_uwsgi /tmp/nginx_scgi /app/backend/data

echo "[MatriNova] Starting Anemia service (port 8000)..."
/opt/venv-anemia/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 &
PID_ANEMIA=$!

echo "[MatriNova] Starting Engines & Platform service (port 8001)..."
/opt/venv-engines/bin/python -m uvicorn engines.api:app --host 127.0.0.1 --port 8001 &
PID_ENGINES=$!

cleanup() {
    echo "[MatriNova] Shutting down services..."
    kill "$PID_ANEMIA" "$PID_ENGINES" 2>/dev/null || true
    wait "$PID_ANEMIA" "$PID_ENGINES" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[MatriNova] Starting Nginx reverse proxy on port 7860..."
exec nginx -c /app/deploy/nginx.conf -g "daemon off;"
