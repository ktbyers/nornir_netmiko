#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

echo "Running ruff format check..."
uv run --frozen ruff format --check .

echo -e "\nRunning ruff linter..."
uv run --frozen ruff check .

echo -e "\nRunning mypy type checker..."
uv run --frozen mypy ./nornir_netmiko/

echo -e "\nRunning uv dependency audit..."
uv audit --locked

echo -e "\nRunning package import smoke check..."
uv run --frozen python -c "import nornir_netmiko"
