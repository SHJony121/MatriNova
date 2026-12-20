#!/bin/sh
set -eu

# Single-origin serving needs no wildcard CORS. Leave empty unless an external origin must call the API.
export ANEMIA_ORIGINS="${ANEMIA_ORIGINS:-}"
export ENGINE_ORIGINS="${ENGINE_ORIGINS:-}"

PORT="${PORT:-7860}"
sed "s/__PORT__/${PORT}/g" /app/deploy/nginx.conf > /tmp/nginx.conf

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

echo "[MatriNova] Starting Nginx (PWA + API reverse proxy) on port ${PORT}..."
exec nginx -c /tmp/nginx.conf -g "daemon off;"
