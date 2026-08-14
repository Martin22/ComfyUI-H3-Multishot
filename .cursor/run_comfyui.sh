#!/usr/bin/env bash
# Launches the ComfyUI dev server (CPU mode) with this pack loaded from
# custom_nodes. Intended to run as a long-lived Cloud Agent terminal.
set -euo pipefail

COMFY_DIR="${COMFY_DIR:-$HOME/ComfyUI}"
COMFY_HOST="${COMFY_HOST:-127.0.0.1}"
COMFY_PORT="${COMFY_PORT:-8188}"

# shellcheck disable=SC1091
source "$COMFY_DIR/.venv/bin/activate"
cd "$COMFY_DIR"

exec python main.py --cpu --listen "$COMFY_HOST" --port "$COMFY_PORT"
