#!/usr/bin/env python3
"""Deterministic per-project memory helper (.agents/memory.md)."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_BYTES = 3072

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("gitlab_token", re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}\b")),
    ("api_key", re.compile(r"\b(?:sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})\b")),
    ("bearer_jwt", re.compile(r"(?:\bBearer\s+[A-Za-z0-9._-]{16,}|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,})")),
    ("auth_url", re.compile(r"(?i)(?:https?|ftp|ssh|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s/'\":]+:[^\s/@'\"]+@[^\s'\"]+")),
    ("credential_assign", re.compile(r"(?i)\b(?:password|passwd|contrase[nñ]a|secret_key|jwt_secret|api_secret|master_key|private_key)\b\s*[:=]\s*['\"]?[^\s'\"]{4,}")),
)


def memory_path(root: Path) -> Path:
    """Return canonical .agents/memory.md path under project root."""
    return root.resolve() / ".agents" / "memory.md"


def scan_secrets(text: str) -> list[str]:
    """Return list of matched secret rule names without echoing secret values."""
    hits: list[str] = []
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append(name)
    return hits


def atomic_write(path: Path, content: str) -> None:
    """Atomically write UTF-8 text to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".memory-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def append_ignore_entry(ignore_file: Path, entry: str) -> bool:
    """Idempotently add entry to gitignore/exclude file; returns True if modified."""
    existing = ignore_file.read_text(encoding="utf-8") if ignore_file.is_file() else ""
    lines = [line.strip() for line in existing.splitlines()]
    if entry in lines:
        return False
    ignore_file.parent.mkdir(parents=True, exist_ok=True)
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    ignore_file.write_text(f"{existing}{prefix}{entry}\n", encoding="utf-8")
    return True


def resolve_git_exclude(root: Path) -> Path | None:
    """Resolve info/exclude path supporting standard repos, worktrees, and submodules."""
    res = root.resolve()
    try:
        proc = subprocess.run(
            ["git", "-C", str(res), "rev-parse", "--git-path", "info/exclude"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            p = Path(proc.stdout.strip())
            return p if p.is_absolute() else (res / p)
    except OSError:
        pass
    git_dir = res / ".git"
    return (git_dir / "info" / "exclude") if git_dir.is_dir() else None


def detect_git_mode(root: Path) -> str:
    """Detect whether .agents/memory.md is ignored in .gitignore, .git/info/exclude, or tracked."""
    res = root.resolve()
    entry = ".agents/memory.md"
    gi = res / ".gitignore"
    if gi.is_file() and entry in [l.strip() for l in gi.read_text(encoding="utf-8", errors="replace").splitlines()]:
        return "gitignore"
    excl = resolve_git_exclude(res)
    if excl and excl.is_file() and entry in [l.strip() for l in excl.read_text(encoding="utf-8", errors="replace").splitlines()]:
        return "exclude"
    if (res / ".git").exists():
        return "tracked"
    return "non-git"


def cmd_status(root: Path) -> int:
    path = memory_path(root)
    git_mode = detect_git_mode(root)
    if not path.is_file():
        print(f"MISSING: {path} (git={git_mode})")
        return 0
    raw = path.read_bytes()
    lines = len(raw.decode("utf-8", errors="replace").splitlines())
    pct = round((len(raw) / MAX_BYTES) * 100)
    print(f"OK: {path} ({len(raw)}/{MAX_BYTES} bytes, {pct}%, {lines} lines, git={git_mode})")
    return 0


def cmd_write(root: Path, force: bool) -> int:
    content = sys.stdin.read()
    hits = scan_secrets(content)
    if hits:
        print(f"BLOCKED: potential secret detected ({', '.join(hits)}). Remove credentials and retry.", file=sys.stderr)
        return 2
    encoded = content.encode("utf-8")
    if not force and len(encoded) > MAX_BYTES:
        print(f"OVER_BUDGET: {len(encoded)} bytes > {MAX_BYTES} bytes. Compact entries before writing.", file=sys.stderr)
        return 3
    path = memory_path(root)
    atomic_write(path, content if content.endswith("\n") or not content else content + "\n")
    print(f"WRITTEN: {path} ({len(encoded)} bytes)")
    return 0


def cmd_git_ignore(root: Path, mode: str) -> int:
    entry = ".agents/memory.md"
    if mode == "track":
        print("GIT_MODE: track (no ignore entry added)")
        return 0
    if mode == "gitignore":
        changed = append_ignore_entry(root.resolve() / ".gitignore", entry)
        print(f"GIT_MODE: gitignore ({'added' if changed else 'already present'})")
        return 0
    if mode == "exclude":
        excl = resolve_git_exclude(root)
        if excl is None:
            print("ERROR: git repository not found for exclude mode", file=sys.stderr)
            return 1
        changed = append_ignore_entry(excl, entry)
        print(f"GIT_MODE: exclude ({'added' if changed else 'already present'})")
        return 0
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage per-project .agents/memory.md")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_status = sub.add_parser("status")
    p_status.add_argument("--root", default=".")

    p_write = sub.add_parser("write")
    p_write.add_argument("--root", default=".")
    p_write.add_argument("--force", action="store_true")

    p_git = sub.add_parser("git-ignore")
    p_git.add_argument("--root", default=".")
    p_git.add_argument("--mode", choices=("track", "gitignore", "exclude"), required=True)

    args = parser.parse_args()
    root = Path(args.root)
    if args.cmd == "status":
        return cmd_status(root)
    if args.cmd == "write":
        return cmd_write(root, args.force)
    if args.cmd == "git-ignore":
        return cmd_git_ignore(root, args.mode)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
