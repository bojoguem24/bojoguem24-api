#!/usr/bin/env bash
# Local venv setup for IDE debugging outside Docker.
# Usage: bash scripts/setup-local.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "==> Creating virtual environment..."
python3 -m venv .venv

echo "==> Installing dependencies..."
.venv/bin/pip install --upgrade pip --quiet
.venv/bin/pip install -e ".[dev]" --quiet

if [ ! -f .env.local ]; then
    echo "==> Creating .env.local with localhost overrides..."
    cp .env.example .env.local
    # Replace Docker service hostnames with localhost for local runs
    sed -i.bak 's|@db:|@localhost:|g'       .env.local
    sed -i.bak 's|redis://redis:|redis://localhost:|g' .env.local
    rm -f .env.local.bak
    echo "    .env.local created — edit GOV_API_KEY before running."
else
    echo "==> .env.local already exists, skipping."
fi

echo ""
echo "Setup complete. Activate with:"
echo "    source .venv/bin/activate"
