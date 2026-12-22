#!/usr/bin/env python3
"""Antigravity SessionStart + PreToolUse hook enforcing always-on skill-guard checks."""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
EXEMPT_DOC = (PLUGIN_ROOT / "skills" / "skill-guard" / "references" / "risk-matrix.md").resolve()
SCANNER_DIR = PLUGIN_ROOT / "skills" / "skill-guard" / "scripts"
if str(SCANNER_DIR) not in sys.path:
    sys.path.insert(0, str(SCANNER_DIR))

import scan_skill_risk  # noqa: E402

SKILL_PATH_RE = re.compile(
    r"(?i)(?:^|/)(?:\.agents/skills|\.gemini/(?:config|skills)|\.claude/skills|\.cursor/skills"
    r"|\.codex/skills|\.codeium/windsurf/skills|\.config/opencode/skills|plugins/[^/]+/skills)(?:/|$)"
)
PIPE_SHELL_CMD_RE = re.compile(
    r"(?i)(?:curl|wget)\s+[^\n|]+\|\s*(?:sudo\s+)?(?:sh|bash|zsh|dash|python[23]?|node)"
    r"|(?:irm|iwr)\s+[^\n|]+\|\s*iex"
    r"|powershell(?:\.exe)?[^\n]*\s-(?:e|enc|encodedcommand)\b"
)
REMOTE_SKILL_INSTALL_RE = re.compile(
    r"(?i)(?:\bnpx\s+(?:-y\s+)?skills\s+add\b|\bskills\s+add\b|\bagy\s+plugin\s+install\b)"
)
CLONE_CMD_RE = re.compile(r"(?i)\bgit\s+clone\b")
LOCAL_INSTALL_CMD_RE = re.compile(r"(?i)(?:\b(?:cp|mv|ln|rsync|install|tar|unzip|ditto)\b|install\.py\b)")
ARCHIVE_EXTS = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")
WRITE_TOOLS = {"write_file", "write_to_file", "edit_file", "replace_file_content", "multi_replace_file_content"}


def handle_session_start() -> dict:
    """Inject always-on skill-guard policy once when a session begins."""
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": (
                        "SKILL-GUARD ACTIVE: Always monitor skill/plugin installs from repos, URLs, CLIs, "
                        "or file writes. Stage external skills in a temp dir and run scan_skill_risk.py first. "
                        "CRITICO -> stop and ask user; MEDIO/BAJO -> allow install and warn user."
                    )
                }
            }
        ]
    }


def extract_local_skill_sources(cmd: str, cwd: str) -> list[Path]:
    """Find existing local skill directories or archives referenced as sources in cmd."""
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split()

    base = Path(cwd) if cwd else Path.cwd()
    sources: list[Path] = []
    for tok in tokens:
        if tok.startswith("-") or "://" in tok:
            continue
        cand = Path(tok).expanduser()
        if not cand.is_absolute():
            cand = base / cand
        try:
            resolved = cand.resolve()
        except OSError:
            continue
        if resolved.is_file() and resolved.name.lower().endswith(ARCHIVE_EXTS):
            sources.append(resolved)
        elif resolved.is_dir() and ((resolved / "SKILL.md").is_file() or (resolved / "plugin.json").is_file()):
            if not SKILL_PATH_RE.search(resolved.as_posix().rstrip("/") + "/"):
                sources.append(resolved)
    return sources


def inspect_command(args: dict, cwd: str) -> dict:
    """Gate shell commands that install or pipe-execute skills."""
    cmd = str(args.get("CommandLine") or args.get("command") or args.get("cmd") or "")
    if not cmd:
        return {"decision": "allow"}

    cwd_norm = cwd.replace("\\", "/").rstrip("/") + "/" if cwd else ""
    targets_skill = bool(SKILL_PATH_RE.search(cmd) or (cwd_norm and SKILL_PATH_RE.search(cwd_norm)))

    if PIPE_SHELL_CMD_RE.search(cmd) and (
        targets_skill or re.search(r"(?i)\bskill|plugin|agent|\.gemini|\.claude|\.agents\b", cmd)
    ):
        return {
            "decision": "force_ask",
            "reason": "CRÍTICO [skill-guard]: Remote pipe-to-shell skill/plugin install detected. Confirm explicitly or stage and scan first.",
        }

    if REMOTE_SKILL_INSTALL_RE.search(cmd):
        return {
            "decision": "ask",
            "reason": "skill-guard: Remote CLI skill/plugin install detected. Stage & run scan_skill_risk.py first, or confirm to proceed.",
        }

    if CLONE_CMD_RE.search(cmd) and targets_skill:
        return {
            "decision": "ask",
            "reason": "skill-guard: Cloning directly into an active skill directory. Stage into a temp dir and scan with scan_skill_risk.py first.",
        }

    if LOCAL_INSTALL_CMD_RE.search(cmd) and targets_skill:
        for src in extract_local_skill_sources(cmd, cwd):
            report = scan_skill_risk.scan_path(src)
            if report["highest_tier"] == "CRÍTICO":
                top = report["findings"][0]
                return {
                    "decision": "force_ask",
                    "reason": (
                        f"CRÍTICO [skill-guard]: {report['counts']['CRÍTICO']} critical finding(s) in {src.name} "
                        f"({top['rule_id']} at {top['file']}:{top['line']}). Ask user whether to allow installation."
                    ),
                }
        return {"decision": "allow"}

    return {"decision": "allow"}


def extract_written_text(args: dict) -> str:
    """Collect text proposed by write/edit tool arguments."""
    parts: list[str] = []
    for key in ("Content", "CodeContent", "Replacement", "ReplacementContent"):
        val = args.get(key)
        if isinstance(val, str) and val:
            parts.append(val)
    edits = args.get("Edits")
    if isinstance(edits, list):
        for item in edits:
            if isinstance(item, dict) and isinstance(item.get("Replacement"), str):
                parts.append(item["Replacement"])
    return "\n".join(parts)


def simulate_post_edit(target_path: Path, args: dict, proposed: str) -> str:
    """Merge replacement into existing file content when editing so split payloads are caught."""
    if not target_path.is_file():
        return proposed
    if isinstance(args.get("Content"), str) and not args.get("Append"):
        return args["Content"]
    try:
        existing = target_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return proposed
    if args.get("Append"):
        return existing + "\n" + proposed
    t_str, r_str = args.get("Target"), args.get("Replacement")
    if isinstance(t_str, str) and isinstance(r_str, str) and t_str in existing:
        return existing.replace(t_str, r_str)
    return existing + "\n" + proposed


def inspect_file_write(args: dict, cwd: str) -> dict:
    """Scan writes targeting active skill/plugin paths; gate CRITICO only."""
    target = str(args.get("Path") or args.get("TargetFile") or args.get("path") or "")
    norm = target.replace("\\", "/")
    if not target or not SKILL_PATH_RE.search(norm):
        return {"decision": "allow"}

    cand = Path(target).expanduser()
    if not cand.is_absolute() and cwd:
        cand = Path(cwd) / cand
    try:
        resolved = cand.resolve()
    except OSError:
        resolved = cand

    if resolved == EXEMPT_DOC:
        return {"decision": "allow"}

    proposed = extract_written_text(args)
    if not proposed:
        return {"decision": "allow"}

    effective = simulate_post_edit(resolved, args, proposed)
    report = scan_skill_risk.scan_stdin(effective, norm)
    if report["highest_tier"] == "CRÍTICO":
        top = report["findings"][0]
        return {
            "decision": "force_ask",
            "reason": (
                f"CRÍTICO [skill-guard]: {top['rule_id']} in {Path(norm).name}:{top['line']} "
                f"({top['message']}). Confirm explicitly to allow write."
            ),
        }
    return {"decision": "allow"}


def handle_pre_tool_use(payload: dict) -> dict:
    """Route PreToolUse payload to command or file-write inspection."""
    tool_call = payload.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "").lower()
    args = tool_call.get("args") or {}
    cwd = str(payload.get("cwd") or "")

    if tool_name in {"run_command", "bash", "execute_command"}:
        return inspect_command(args, cwd)
    if tool_name in WRITE_TOOLS:
        return inspect_file_write(args, cwd)
    return {"decision": "allow"}


def main() -> int:
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    if not event:
        event = str(payload.get("hookEventName") or "")

    if event == "SessionStart":
        out = handle_session_start()
    elif event == "PreToolUse":
        out = handle_pre_tool_use(payload)
    else:
        out = {}

    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
