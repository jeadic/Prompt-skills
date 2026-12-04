#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://gitforge.nandlab.es/admini/Prompt-skills.git"
SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [[ -n "$SCRIPT_DIR" && -f "$SCRIPT_DIR/install.py" ]]; then
  INSTALLER_PY="$SCRIPT_DIR/install.py"
else
  TARGET_REPO="${HOME}/Prompt-skills"
  if [[ -d "$TARGET_REPO/.git" ]]; then
    git -C "$TARGET_REPO" pull --ff-only
  else
    git clone "$REPO_URL" "$TARGET_REPO"
  fi
  INSTALLER_PY="$TARGET_REPO/install.py"
fi

if command -v python3 >/dev/null 2>&1; then
  PY_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="python"
else
  echo "Error: Python 3 is required to run install.py." >&2
  exit 1
fi

exec "$PY_BIN" "$INSTALLER_PY" "$@"

