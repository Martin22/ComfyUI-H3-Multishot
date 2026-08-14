#!/usr/bin/env bash
# Idempotent Cloud Agent setup for the ComfyUI-H3-Multishot node pack.
#
# This repository IS a ComfyUI custom-node pack, so a usable dev environment
# means "a ComfyUI install that loads this pack". We clone a pinned ComfyUI,
# create a CPU-only virtualenv, install ComfyUI's dependencies, and symlink
# this checkout into ComfyUI/custom_nodes so edits here are live in the server.
set -euo pipefail

# Repo root = the directory that contains this .cursor/ folder.
PACK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

COMFY_DIR="${COMFY_DIR:-$HOME/ComfyUI}"
COMFY_REF="${COMFY_REF:-v0.33.1}"   # >= v0.30.0 is required for native MiniMax-H3
VENV_DIR="$COMFY_DIR/.venv"

echo "[h3-setup] pack=$PACK_DIR comfy=$COMFY_DIR ref=$COMFY_REF"

# 0) System deps. The default image ships python3.12 without the venv/ensurepip
#    module, which `python -m venv` needs. Install it once (no-op if present).
if ! python3 -m ensurepip --version >/dev/null 2>&1; then
  echo "[h3-setup] installing python3-venv (ensurepip missing)"
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends python3.12-venv
fi

# 1) ComfyUI checkout (pinned). Clone once; reuse on later runs.
if [ ! -d "$COMFY_DIR/.git" ]; then
  echo "[h3-setup] cloning ComfyUI $COMFY_REF"
  git clone --depth 1 --branch "$COMFY_REF" \
    https://github.com/comfyanonymous/ComfyUI.git "$COMFY_DIR"
else
  echo "[h3-setup] ComfyUI already present, skipping clone"
fi

# 2) CPU-only virtualenv.
if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo "[h3-setup] creating venv"
  python3 -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
python -m pip install --upgrade pip >/dev/null

# 3) Install CPU torch first so ComfyUI's unpinned `torch` stays CPU-only
#    (avoids pulling multi-GB CUDA wheels on a GPU-less Cloud Agent VM).
if ! python -c "import torch" 2>/dev/null; then
  echo "[h3-setup] installing CPU torch stack"
  python -m pip install --index-url https://download.pytorch.org/whl/cpu \
    torch torchvision torchaudio
else
  echo "[h3-setup] torch already installed"
fi

# 4) ComfyUI dependencies (torch already satisfied above, so not re-fetched).
echo "[h3-setup] installing ComfyUI requirements"
python -m pip install -r "$COMFY_DIR/requirements.txt"

# 5) Symlink this pack into ComfyUI/custom_nodes so the server loads it.
mkdir -p "$COMFY_DIR/custom_nodes"
ln -sfn "$PACK_DIR" "$COMFY_DIR/custom_nodes/ComfyUI-H3-Multishot"
echo "[h3-setup] linked pack -> $COMFY_DIR/custom_nodes/ComfyUI-H3-Multishot"

echo "[h3-setup] done"
