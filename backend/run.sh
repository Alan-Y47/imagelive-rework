#!/usr/bin/env bash
set -euo pipefail

host="${BACKEND_HOST:-0.0.0.0}"
port="${BACKEND_PORT:-47840}"
workers="${BACKEND_WORKERS:-4}"

args=(
  main:app
  --workers "$workers"
  --worker-class uvicorn.workers.UvicornWorker
  --bind "$host:$port"
  --timeout 120
)

if [[ -n "${TLS_KEY_FILE:-}" && -n "${TLS_CERT_FILE:-}" ]]; then
  args+=(--keyfile "$TLS_KEY_FILE" --certfile "$TLS_CERT_FILE")
fi

exec gunicorn "${args[@]}"
