#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SKILL_DIR/.venv"
VENV_PY="$VENV_DIR/bin/python"
REQ_FILE="$SKILL_DIR/requirements.txt"
ENV_EXAMPLE="$SKILL_DIR/.env.example"
ENV_FILE="$SKILL_DIR/.env"

echo "[1/5] Checking Python..."
PYTHON_BIN="${PYTHON_BIN:-python3}"
"$PYTHON_BIN" --version

echo "[2/5] Checking .NET 8 runtime..."
if command -v dotnet >/dev/null 2>&1; then
  dotnet --list-runtimes
else
  echo "WARNING: 'dotnet' not found in PATH. YuantaSparkAPI.dll targets .NET 8.0; install .NET 8 SDK/Runtime." >&2
fi

if [ ! -x "$VENV_PY" ]; then
  echo "[3/5] Creating virtual environment at $VENV_DIR ..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
else
  echo "[3/5] Virtual environment already exists at $VENV_DIR"
fi

echo "[4/5] Installing pythonnet and dependencies..."
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r "$REQ_FILE"

if [ ! -f "$ENV_FILE" ]; then
  cp "$ENV_EXAMPLE" "$ENV_FILE"
  echo "[5/5] Created .env from .env.example at $ENV_FILE"
else
  echo "[5/5] .env already exists at $ENV_FILE (left untouched)"
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Edit $ENV_FILE and fill in YUANTA_ACCOUNT, YUANTA_PASSWORD, YUANTA_CERT_PATH, YUANTA_CERT_PASSWORD, YUANTA_SDK_DIR."
echo "  2. Verify installation:"
echo "     \"$VENV_PY\" \"$SKILL_DIR/scripts/query_quote.py\" --help"
