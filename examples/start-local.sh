#!/usr/bin/env bash
# Ejecutar desde la raíz de Workflow Board. Compose publica solo en loopback.
set -euo pipefail
umask 077
: "${WORKFLOW_BOARD_PASSWORD:?Define WORKFLOW_BOARD_PASSWORD}"
data="${BOARD_DATA:-$HOME/.workflow-board}"
mkdir -p "$data"
if [[ ! -s "$data/cert.pem" || ! -s "$data/key.pem" ]]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj /CN=localhost \
        -addext subjectAltName=DNS:localhost,IP:127.0.0.1 \
        -keyout "$data/key.pem" -out "$data/cert.pem"
fi
exec python3 -B plugins/feature-board/skills/feature-board/scripts/board-server.py \
    --workflow "${1:-examples/skills/doc-flow}" --data "$data/projects" \
    --origin https://localhost:8765 --bind "${2:-127.0.0.1}" --port 8765 \
    --cert "$data/cert.pem" --key "$data/key.pem"
