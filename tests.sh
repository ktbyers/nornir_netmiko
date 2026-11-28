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

echo -e "\nRunning offline tests, coverage, and distribution checks..."
uv run --locked pytest --cov=nornir_netmiko --cov-branch --cov-report=term-missing --cov-fail-under=100

# AI agents must also perform mutation validation as described in AGENTS.md.
