#!/usr/bin/env python3
"""Antigravity PreInvocation + PreToolUse hook enforcing persistent strict-code mode."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

UNLOCK_PATTERNS = (
    re.compile(r"(?i)(?:^|\s)/?unlock-code\b"),
    re.compile(r"(?i)\b(?:stop|exit|disable)\s+e?strict-code\b"),
    re.compile(r"(?i)\b(?:ya puedes crear c[oó]digo|desbloquear c[oó]digo)\b"),
)

ACTIVATE_PATTERNS = (
    re.compile(r"(?i)(?:^|\s)/?e?strict-code\b"),
)


def state_file_path() -> Path:
    """Return shared persistent JSON state path for conversation strict-code flags."""
    override = os.environ.get("STRICT_CODE_STATE_FILE")
    if override:
        return Path(override)
    base_dir = Path.home() / ".gemini" / "config"
    if not base_dir.exists():
        try:
            base_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            base_dir = Path(tempfile.gettempdir())
    return base_dir / "strict_code_state.json"


def load_state(path: Path) -> dict[str, bool]:
    """Load conversation lock map safely."""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(path: Path, state: dict[str, bool]) -> None:
    """Persist conversation lock map."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def is_path_in_workspace(target_path: str, workspace_paths: list[str]) -> bool:
    """Return True if target_path resolves inside any active workspacePaths entry."""
    if not target_path or not workspace_paths:
        return False
    try:
        target = Path(target_path).resolve()
    except OSError:
        return False
    for ws in workspace_paths:
        try:
            ws_res = Path(ws).resolve()
            if target == ws_res or ws_res in target.parents:
                return True
        except OSError:
            continue
    return False


def handle_pre_invocation(payload: dict, state_path: Path) -> dict:
    """Update lock state from lastUserInput and inject reminder once per turn."""
    conv_id = str(payload.get("conversationId") or "default")
    user_input = str(payload.get("lastUserInput") or "")
    inv_num = int(payload.get("invocationNum") or 0)

    state = load_state(state_path)
    was_active = bool(state.get(conv_id, False))

    # Check unlock before activate so "stop strict-code" unlocks rather than re-locking
    if any(p.search(user_input) for p in UNLOCK_PATTERNS):
        if was_active:
            state.pop(conv_id, None)
            save_state(state_path, state)
            if inv_num == 0:
                return {
                    "injectSteps": [
                        {
                            "systemMessage": {
                                "systemMessage": (
                                    "STRICT-CODE UNLOCKED: File creation/editing and code generation "
                                    "are now permitted for this conversation."
                                )
                            }
                        }
                    ]
                }
        return {}

    if any(p.search(user_input) for p in ACTIVATE_PATTERNS):
        if not was_active:
            state[conv_id] = True
            save_state(state_path, state)
        if inv_num == 0:
            return {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": (
                                "STRICT-CODE LOCK ACTIVE: Do NOT create, edit, or delete files, and "
                                "do NOT generate implementation code. You may read files, analyze, "
                                "plan, or ask questions until the user sends 'unlock-code'."
                            )
                        }
                    }
                ]
            }
        return {}

    if was_active and inv_num == 0:
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": (
                            "STRICT-CODE REMINDER (STILL LOCKED): Do NOT write or edit files or "
                            "generate implementation code until the user explicitly sends 'unlock-code'."
                        )
                    }
                }
            ]
        }
    return {}


def handle_pre_tool_use(payload: dict, state_path: Path) -> dict:
    """Block file write/edit tools when strict-code is active for this conversation."""
    conv_id = str(payload.get("conversationId") or "default")
    state = load_state(state_path)
    if state.get(conv_id, False):
        return {
            "decision": "deny",
            "reason": (
                "Blocked by strict-code hook: file modifications are locked in this conversation "
                "until the user sends 'unlock-code'."
            ),
        }

    tool_args = (payload.get("toolCall") or {}).get("args") or {}
    target = str(tool_args.get("Path") or tool_args.get("TargetFile") or "")
    workspaces = payload.get("workspacePaths") or []
    if is_path_in_workspace(target, workspaces):
        return {"decision": "allow"}
    return {"decision": "ask", "reason": "Non-workspace path check."}


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    if not event:
        event = str(payload.get("hookEventName") or "")

    s_path = state_file_path()
    if event == "PreInvocation":
        out = handle_pre_invocation(payload, s_path)
    elif event == "PreToolUse":
        out = handle_pre_tool_use(payload, s_path)
    else:
        out = {}

    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

