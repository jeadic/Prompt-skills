#!/usr/bin/env python3
"""Helper CLI for code-model-router (.agents/model-router.json & skeleton-handoff.md)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_HANDOFF_BYTES = 2048
HANDOFF_REL = ".agents/skeleton-handoff.md"
CONFIG_REL = ".agents/model-router.json"

DEFAULT_TIERS: dict[str, dict[str, str]] = {
    "T1": {"antigravity": "pro", "claude": "opus", "role": "skeleton/architecture/hard-debug"},
    "T2": {"antigravity": "flash", "claude": "sonnet", "role": "bounded-implementation/tests"},
    "T3": {"antigravity": "flash_lite", "claude": "haiku", "role": "boilerplate/docstrings/triage"},
}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("gitlab_token", re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}\b")),
    ("api_key", re.compile(r"\b(?:sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})\b")),
    ("bearer_jwt", re.compile(r"(?:\bBearer\s+[A-Za-z0-9._-]{16,}|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,})")),
    ("auth_url", re.compile(r"(?i)(?:https?|ftp|ssh|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s/'\":]+:[^\s/@'\"]+@[^\s'\"]+")),
    ("credential_assign", re.compile(r"(?i)\b(?:password|passwd|contrase[nñ]a|secret_key|jwt_secret|api_secret|master_key|private_key)\b\s*[:=]\s*['\"]?[^\s'\"]{4,}")),
)


def _configure_stdio() -> None:
    """Ensure UTF-8 stdio on Windows consoles."""
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def scan_secrets(text: str) -> list[str]:
    """Return matched secret rule names without echoing values."""
    return [name for name, pat in SECRET_PATTERNS if pat.search(text)]


def atomic_write(path: Path, content: str) -> None:
    """Atomically write UTF-8 LF text to target path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".router-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def resolve_git_exclude(root: Path) -> Path | None:
    """Resolve info/exclude path for repos, worktrees, and submodules."""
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


def load_overrides(root: Path) -> dict[str, object]:
    """Load optional .agents/model-router.json and memory.md router hint."""
    res = root.resolve()
    cfg_path = res / CONFIG_REL
    cfg_data: dict[str, object] = {}
    cfg_error: str | None = None
    if cfg_path.is_file():
        try:
            parsed = json.loads(cfg_path.read_text(encoding="utf-8-sig", errors="replace"))
            if isinstance(parsed, dict):
                cfg_data = parsed
            else:
                cfg_error = f"{cfg_path} must contain a JSON object"
        except Exception as exc:
            cfg_error = f"invalid JSON in {cfg_path}: {exc}"

    mem_hints: list[str] = []
    mem_path = res / ".agents" / "memory.md"
    if mem_path.is_file():
        for line in mem_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if re.search(r"(?i)\b(?:code-model-router|model-router)\b", line):
                mem_hints.append(line.strip())

    return {
        "config_path": str(cfg_path),
        "config_present": cfg_path.is_file(),
        "config_error": cfg_error,
        "config": cfg_data,
        "memory_hints": mem_hints,
        "default_tiers": DEFAULT_TIERS,
    }


def _handoff_git_mode(root: Path) -> str:
    res = root.resolve()
    try:
        inside = subprocess.run(
            ["git", "-C", str(res), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip().lower() != "true":
            return "non-git"
        proc = subprocess.run(
            ["git", "-C", str(res), "check-ignore", "-q", HANDOFF_REL],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if proc.returncode == 0:
            return "ignored"
    except OSError:
        return "non-git"
    return "tracked"


def _merged_tiers(custom_cfg: dict[str, object]) -> dict[str, dict[str, str]]:
    """Deep-merge partial tier overrides over DEFAULT_TIERS."""
    merged = {k: dict(v) for k, v in DEFAULT_TIERS.items()}
    raw_tiers = custom_cfg.get("tiers")
    if isinstance(raw_tiers, dict):
        for tier_key, tier_val in raw_tiers.items():
            if isinstance(tier_val, dict):
                base = merged.get(str(tier_key), {})
                merged[str(tier_key)] = {**base, **{str(k): str(v) for k, v in tier_val.items()}}
    return merged


def cmd_config(root: Path) -> int:
    """Print resolved tier mapping, overrides, and sibling integration status."""
    res = root.resolve()
    info = load_overrides(res)
    if info["config_error"]:
        print(f"CONFIG: ERROR ({info['config_error']})", file=sys.stderr)
        return 1
    if info["config_present"]:
        cfg_obj = dict(info["config"]) if isinstance(info["config"], dict) else {}
        resolved = {**cfg_obj, "tiers": _merged_tiers(cfg_obj)}
        print(f"CONFIG: CUSTOM ({info['config_path']})")
        print(json.dumps(resolved, indent=2))
    else:
        print(f"CONFIG: DEFAULT (no {info['config_path']})")
        print(json.dumps({"tiers": DEFAULT_TIERS}, indent=2))

    hints = info["memory_hints"]
    if hints:
        print("MEMORY_OVERRIDES:")
        for h in hints:
            print(f"  {h}")

    graph_file = res / "graphify-out" / "graph.json"
    print(f"GRAPH: {'PRESENT (' + str(graph_file) + ')' if graph_file.is_file() else 'MISSING'}")
    return 0


def cmd_status(root: Path) -> int:
    """Report config, graph presence, and skeleton-handoff.md state."""
    res = root.resolve()
    info = load_overrides(res)
    if info["config_error"]:
        print(f"CONFIG: ERROR ({info['config_error']})")
    elif info["config_present"]:
        print(f"CONFIG: CUSTOM ({info['config_path']})")
    else:
        print("CONFIG: DEFAULT")

    graph_file = res / "graphify-out" / "graph.json"
    print(f"GRAPH: {'PRESENT' if graph_file.is_file() else 'MISSING'}")

    hp = res / HANDOFF_REL
    if not hp.is_file():
        print(f"HANDOFF: ABSENT ({hp})")
        return 0
    raw = hp.read_bytes()
    pct = round((len(raw) / MAX_HANDOFF_BYTES) * 100)
    print(f"HANDOFF: PRESENT ({hp}, {len(raw)}/{MAX_HANDOFF_BYTES} bytes, {pct}%, git={_handoff_git_mode(res)})")
    return 0


def cmd_write_handoff(root: Path, force: bool) -> int:
    """Write .agents/skeleton-handoff.md from stdin with secret and budget checks."""
    content = sys.stdin.read()
    if not content.strip():
        print("EMPTY: handoff content is empty.", file=sys.stderr)
        return 1
    hits = scan_secrets(content)
    if hits:
        print(f"BLOCKED: potential secret detected ({', '.join(hits)}).", file=sys.stderr)
        return 2
    normalized = content if (not content or content.endswith("\n")) else content + "\n"
    encoded = normalized.encode("utf-8")
    if not force and len(encoded) > MAX_HANDOFF_BYTES:
        print(
            f"OVER_BUDGET: {len(encoded)} bytes > {MAX_HANDOFF_BYTES} bytes. Compress handoff before writing.",
            file=sys.stderr,
        )
        return 3
    hp = root.resolve() / HANDOFF_REL
    atomic_write(hp, normalized)
    print(f"WRITTEN: {hp} ({len(encoded)}/{MAX_HANDOFF_BYTES} bytes)")
    return 0


def cmd_check_handoff(root: Path) -> int:
    """Validate existing .agents/skeleton-handoff.md size and secret safety."""
    hp = root.resolve() / HANDOFF_REL
    if not hp.is_file():
        print(f"MISSING: {hp}", file=sys.stderr)
        return 4
    text = hp.read_text(encoding="utf-8", errors="replace")
    hits = scan_secrets(text)
    if hits:
        print(f"BLOCKED: potential secret detected ({', '.join(hits)}).", file=sys.stderr)
        return 2
    size = len(text.encode("utf-8"))
    if size > MAX_HANDOFF_BYTES:
        print(f"OVER_BUDGET: {size} bytes > {MAX_HANDOFF_BYTES} bytes.", file=sys.stderr)
        return 3
    print(f"OK: {hp} ({size}/{MAX_HANDOFF_BYTES} bytes, 0 secret hits)")
    return 0


def cmd_clean_handoff(root: Path) -> int:
    """Remove temporary .agents/skeleton-handoff.md once implementation completes."""
    hp = root.resolve() / HANDOFF_REL
    if hp.is_file():
        hp.unlink()
        print(f"REMOVED: {hp}")
    else:
        print(f"ABSENT: {hp}")
    return 0


def cmd_git_ignore(root: Path, mode: str) -> int:
    """Idempotently ignore .agents/skeleton-handoff.md in .gitignore or info/exclude."""
    res = root.resolve()
    target = Path(res / ".gitignore") if mode == "gitignore" else resolve_git_exclude(res)
    if target is None:
        print("ERROR: git repository not found for exclude mode", file=sys.stderr)
        return 1
    existing = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else ""
    lines = {line.strip().lstrip("/") for line in existing.splitlines() if line.strip()}
    if HANDOFF_REL in lines:
        print(f"GIT_MODE: {mode} (already present)")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    target.write_text(f"{existing}{prefix}{HANDOFF_REL}\n", encoding="utf-8")
    print(f"GIT_MODE: {mode} (added)")
    return 0


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Manage code-model-router config and handoff.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("config", "status", "check-handoff", "clean-handoff"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")

    p_write = sub.add_parser("write-handoff")
    p_write.add_argument("--root", default=".")
    p_write.add_argument("--force", action="store_true")

    p_git = sub.add_parser("git-ignore")
    p_git.add_argument("--root", default=".")
    p_git.add_argument("--mode", choices=("gitignore", "exclude"), required=True)

    args = parser.parse_args()
    root = Path(args.root)
    if args.cmd == "config":
        return cmd_config(root)
    if args.cmd == "status":
        return cmd_status(root)
    if args.cmd == "write-handoff":
        return cmd_write_handoff(root, args.force)
    if args.cmd == "check-handoff":
        return cmd_check_handoff(root)
    if args.cmd == "clean-handoff":
        return cmd_clean_handoff(root)
    if args.cmd == "git-ignore":
        return cmd_git_ignore(root, args.mode)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

