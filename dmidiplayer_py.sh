#!/usr/bin/env bash
# Launch the PyQt6 dmidiplayer port from the repository root.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$ROOT/drumstick:$ROOT/dmidiplayer${PYTHONPATH:+:$PYTHONPATH}"
exec "${PYTHON_BIN:-python3}" -m dmidiplayer_py "$@"
