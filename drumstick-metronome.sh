#!/usr/bin/env bash
# Launch the Drumstick command-line metronome utility from the repository root.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$ROOT/drumstick:$ROOT/dmidiplayer${PYTHONPATH:+:$PYTHONPATH}"
exec "${PYTHON_BIN:-python3}" -m drumstick_py.utils.metronome "$@"
