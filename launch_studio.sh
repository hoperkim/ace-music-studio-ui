#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ "$(uname -s)" == Darwin && -f "$SCRIPT_DIR/bin/mac-0.3.0.paths" ]]; then
  exec /bin/bash "$SCRIPT_DIR/launch_mac.command" "$@"
fi

PYTHON_BIN="python3"
if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$SCRIPT_DIR/.venv/bin/python"
fi

exec "$PYTHON_BIN" "$SCRIPT_DIR/ace_studio_ui.py" "$@"
