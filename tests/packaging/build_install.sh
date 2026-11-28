#!/usr/bin/env bash
set -euo pipefail

# Inputs come from pytest, not from the distribution being tested.
uv_command=("$TEST_UV")
build=("${uv_command[@]}" build --python "$TEST_PYTHON" --out-dir dist)
case "$TEST_ARTIFACT" in
  wheel) "${build[@]}" --wheel "$TEST_SOURCE" ;;
  sdist)
    "${build[@]}" --sdist "$TEST_SOURCE"
    sdists=(dist/*.tar.gz)
    "${build[@]}" --wheel "${sdists[0]}"
    ;;
  *) echo "Unknown artifact: $TEST_ARTIFACT" >&2; exit 2 ;;
esac

env_dir="$PWD/venv"
wheels=(dist/*.whl)
"${uv_command[@]}" venv --python "$TEST_PYTHON" "$env_dir"
"${uv_command[@]}" --directory "$TEST_SOURCE" export --frozen --no-dev --no-emit-project \
  --output-file "$PWD/requirements.txt"
"${uv_command[@]}" pip sync --python "$env_dir" requirements.txt
"${uv_command[@]}" pip install --no-deps --python "$env_dir" "${wheels[0]}"
