#!/usr/bin/env python3
"""Deterministic phase-state & skill-discovery helper for project-flow."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

STATE_REL = ".agents/project-flow.json"
PHASES = ("init", "design", "context", "implement", "verify", "release")
STATUSES = ("pending", "in_progress", "awaiting_approval", "completed", "skipped")
PROFILES = {
    "full": set(PHASES),
    "feature": {"design", "context", "implement", "verify"},
    "release": {"verify", "release"},
}

PIPELINE_SKILLS = (
    "prefold",
    "repo-flow",
    "grill-me",
    "strict-code",
    "tan",
    "memory",
    "memory-graf",
    "caveman",
    "cavedeep",
    "code-model-router",
    "frontend-design",
    "modern-web-design-guidelines",
    "web-design-guidelines",
    "uli",
    "docker-test-lab",
    "security-audit",
    "deep-security-audit",
)

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", "target", "vendor"}
CODE_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".cs", ".php", ".rb", ".c", ".cpp", ".h", ".hpp"}
WEB_EXTS = {".html", ".css", ".scss", ".tsx", ".jsx", ".vue", ".svelte"}


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def state_path(root: Path) -> Path:
    return root.resolve() / STATE_REL


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".flow-", suffix=".tmp", dir=str(path.parent))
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


def load_state(root: Path) -> dict | None:
    sp = state_path(root)
    if not sp.is_file():
        return None
    return json.loads(sp.read_text(encoding="utf-8-sig", errors="replace"))


def save_state(root: Path, data: dict) -> None:
    data["updated_at"] = _now_iso()
    atomic_write(state_path(root), json.dumps(data, indent=2) + "\n")


def resolve_git_exclude(root: Path) -> Path | None:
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
    res = root.resolve()
    gi = res / ".gitignore"
    if gi.is_file() and STATE_REL in {l.strip().lstrip("/") for l in gi.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()}:
        return "gitignore"
    excl = resolve_git_exclude(res)
    if excl and excl.is_file() and STATE_REL in {l.strip().lstrip("/") for l in excl.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()}:
        return "exclude"
    try:
        inside = subprocess.run(
            ["git", "-C", str(res), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip().lower() != "true":
            return "non-git"
        chk = subprocess.run(
            ["git", "-C", str(res), "check-ignore", "-q", STATE_REL],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return "ignored" if chk.returncode == 0 else "tracked"
    except OSError:
        return "non-git"


def scan_repo_signals(root: Path) -> dict[str, object]:
    """Inspect repo signals safely to suggest auto-skips."""
    res = root.resolve()
    has_git = (res / ".git").exists()
    has_dev_log = (res / "DEV_LOG.md").is_file()
    has_memory = (res / ".agents" / "memory.md").is_file()
    has_graph = (res / "graphify-out" / "graph.json").is_file()
    has_installer = (res / "install.sh").is_file()
    has_docker = any((res / name).is_file() for name in ("Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"))

    code_files = 0
    web_files = 0
    if res.is_dir():
        for _, dirs, files in os.walk(res):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in files:
                ext = Path(fname).suffix.lower()
                if ext in CODE_EXTS:
                    code_files += 1
                if ext in WEB_EXTS:
                    web_files += 1

    return {
        "has_git": has_git,
        "has_dev_log": has_dev_log,
        "has_memory": has_memory,
        "has_graph": has_graph,
        "has_installer": has_installer,
        "has_docker": has_docker,
        "code_files": code_files,
        "web_files": web_files,
        "suggest_skip": {
            "prefold": has_git or code_files > 0 or web_files > 0,
            "memory-graf": code_files < 25,
            "frontend-design": web_files == 0,
            "modern-web-design-guidelines": web_files == 0,
            "web-design-guidelines": web_files == 0,
            "uli": not has_installer,
            "docker-test-lab": not (has_installer or has_docker),
        },
    }


def _scan_plugins_root(plugins_dir: Path, found: dict[str, str], excluded: set[str] | None = None) -> None:
    if not plugins_dir.is_dir():
        return
    excl = excluded or set()
    for cat in sorted(plugins_dir.iterdir()):
        if not cat.is_dir() or cat.name in excl:
            continue
        skills_dir = cat / "skills"
        if not skills_dir.is_dir():
            continue
        for sk in sorted(skills_dir.iterdir()):
            if sk.is_dir() and (sk / "SKILL.md").is_file() and sk.name not in found:
                found[sk.name] = str((sk / "SKILL.md").resolve())


def _scan_flat_skills(skills_dir: Path, found: dict[str, str]) -> None:
    if not skills_dir.is_dir():
        return
    for sk in sorted(skills_dir.iterdir()):
        if sk.is_dir() and (sk / "SKILL.md").is_file() and sk.name not in found:
            found[sk.name] = str((sk / "SKILL.md").resolve())


def discover_available_skills(root: Path) -> dict[str, str]:
    """Locate installed pipeline skills across workspace, plugins.json, global AI dirs, and sibling plugins."""
    found: dict[str, str] = {}
    res = root.resolve()
    home = Path.home()

    _scan_flat_skills(res / ".agents" / "skills", found)
    _scan_flat_skills(res / ".agent" / "skills", found)

    plugins_json = home / ".gemini" / "config" / "plugins.json"
    if plugins_json.is_file():
        try:
            cfg = json.loads(plugins_json.read_text(encoding="utf-8-sig", errors="replace"))
            for entry in cfg.get("entries", []) or []:
                if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                    p = Path(entry["path"]).expanduser()
                    excl = set(entry.get("exclude") or [])
                    _scan_plugins_root(p, found, excl)
        except Exception:
            pass

    for flat_dir in (
        home / ".gemini" / "config" / "skills",
        home / ".agents" / "skills",
        home / ".claude" / "skills",
        home / ".cursor" / "skills",
        home / ".codex" / "skills",
        home / ".gemini" / "skills",
    ):
        _scan_flat_skills(flat_dir, found)

    resolved_file = Path(__file__).resolve()
    if len(resolved_file.parents) > 2:
        _scan_flat_skills(resolved_file.parents[2], found)
    if len(resolved_file.parents) > 4:
        _scan_plugins_root(resolved_file.parents[4], found)
    return found


def cmd_detect_skills(root: Path, as_json: bool) -> int:
    avail = discover_available_skills(root)
    signals = scan_repo_signals(root)
    skills_status = {name: ("FOUND" if name in avail else "MISSING") for name in PIPELINE_SKILLS}
    if as_json:
        print(json.dumps({"skills": skills_status, "paths": {k: avail[k] for k in PIPELINE_SKILLS if k in avail}, "signals": signals}, indent=2))
        return 0
    for name in PIPELINE_SKILLS:
        st = skills_status[name]
        loc = f" ({avail[name]})" if name in avail else ""
        print(f"{st}\t{name}{loc}")
    print(f"SIGNALS: {json.dumps(signals)}")
    return 0


def cmd_init(root: Path, profile: str, force: bool) -> int:
    sp = state_path(root)
    if sp.is_file() and not force:
        print(f"EXISTS: {sp} (use `status` or `--force`)", file=sys.stderr)
        return 1
    active_set = PROFILES[profile]
    signals = scan_repo_signals(root)
    phases: dict[str, dict[str, str]] = {}
    first_active: str | None = None
    for ph in PHASES:
        if ph not in active_set:
            phases[ph] = {"status": "skipped", "note": f"Excluded by profile '{profile}'"}
        else:
            if first_active is None:
                first_active = ph
            phases[ph] = {"status": "pending", "note": ""}

    payload = {
        "schema_version": 1,
        "profile": profile,
        "current_phase": first_active or "release",
        "gates": {"design_to_implement": False, "verify_to_release": False},
        "signals": signals,
        "phases": phases,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    save_state(root, payload)
    print(f"INITIALIZED: {sp} (profile={profile}, current={payload['current_phase']})")
    return 0


def cmd_status(root: Path) -> int:
    sp = state_path(root)
    git_mode = detect_git_mode(root)
    if not sp.is_file():
        print(f"MISSING: {sp} (git={git_mode})")
        return 0
    data = load_state(root)
    assert data is not None
    print(f"OK: {sp} (profile={data.get('profile')}, current={data.get('current_phase')}, git={git_mode})")
    print(f"GATES: {json.dumps(data.get('gates', {}))}")
    for ph in PHASES:
        info = (data.get("phases") or {}).get(ph, {})
        st = info.get("status", "pending")
        note = f" — {info['note']}" if info.get("note") else ""
        print(f"  {ph}: {st}{note}")
    return 0


def cmd_set_phase(root: Path, phase: str, status: str, approve_gate: bool, note: str | None) -> int:
    data = load_state(root)
    if data is None:
        print(f"MISSING: {state_path(root)}. Run `init` first.", file=sys.stderr)
        return 2
    gates = data.setdefault("gates", {"design_to_implement": False, "verify_to_release": False})
    phases = data.setdefault("phases", {})

    if phase == "implement" and status in ("in_progress", "completed"):
        design_entry = phases.setdefault("design", {"status": "pending", "note": ""})
        design_st = design_entry.get("status", "pending")
        if design_st != "skipped" and not gates.get("design_to_implement", False):
            if approve_gate:
                gates["design_to_implement"] = True
                if design_st in ("awaiting_approval", "in_progress"):
                    design_entry["status"] = "completed"
            else:
                print("GATE_BLOCKED: design_to_implement requires `--approve-gate` after user confirmation.", file=sys.stderr)
                return 3

    if phase == "release" and status in ("in_progress", "completed"):
        verify_entry = phases.setdefault("verify", {"status": "pending", "note": ""})
        verify_st = verify_entry.get("status", "pending")
        if verify_st != "skipped" and not gates.get("verify_to_release", False):
            if approve_gate:
                gates["verify_to_release"] = True
                if verify_st in ("awaiting_approval", "in_progress"):
                    verify_entry["status"] = "completed"
            else:
                print("GATE_BLOCKED: verify_to_release requires `--approve-gate` after user confirmation.", file=sys.stderr)
                return 3

    if phase == "design" and status == "completed" and approve_gate:
        gates["design_to_implement"] = True
    if phase == "verify" and status == "completed" and approve_gate:
        gates["verify_to_release"] = True

    entry = phases.setdefault(phase, {})
    entry["status"] = status
    if note is not None:
        entry["note"] = note
    data["current_phase"] = phase
    save_state(root, data)
    print(f"UPDATED: {phase}={status} (gates={json.dumps(gates)})")
    return 0


def cmd_git_ignore(root: Path, mode: str) -> int:
    res = root.resolve()
    if mode == "track":
        print("GIT_MODE: track (no ignore entry added)")
        return 0
    target = Path(res / ".gitignore") if mode == "gitignore" else resolve_git_exclude(res)
    if target is None:
        print("ERROR: git repository not found for exclude mode", file=sys.stderr)
        return 1
    existing = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else ""
    lines = {l.strip().lstrip("/") for l in existing.splitlines() if l.strip()}
    if STATE_REL in lines:
        print(f"GIT_MODE: {mode} (already present)")
        return 0
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    atomic_write(target, f"{existing}{prefix}{STATE_REL}\n")
    print(f"GIT_MODE: {mode} (added)")
    return 0


def cmd_reset(root: Path, remove: bool) -> int:
    sp = state_path(root)
    if not sp.is_file():
        print(f"ABSENT: {sp}")
        return 0
    if remove:
        sp.unlink()
        print(f"REMOVED: {sp}")
        return 0
    data = load_state(root)
    assert data is not None
    return cmd_init(root, str(data.get("profile") or "full"), force=True)


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Manage project-flow lifecycle state and skill discovery.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--root", default=".")
    p_init.add_argument("--profile", choices=sorted(PROFILES), default="full")
    p_init.add_argument("--force", action="store_true")

    p_status = sub.add_parser("status")
    p_status.add_argument("--root", default=".")

    p_det = sub.add_parser("detect-skills")
    p_det.add_argument("--root", default=".")
    p_det.add_argument("--json", action="store_true")

    p_set = sub.add_parser("set-phase")
    p_set.add_argument("--root", default=".")
    p_set.add_argument("--phase", choices=PHASES, required=True)
    p_set.add_argument("--status", choices=STATUSES, required=True)
    p_set.add_argument("--approve-gate", action="store_true")
    p_set.add_argument("--note")

    p_git = sub.add_parser("git-ignore")
    p_git.add_argument("--root", default=".")
    p_git.add_argument("--mode", choices=("track", "gitignore", "exclude"), required=True)

    p_reset = sub.add_parser("reset")
    p_reset.add_argument("--root", default=".")
    p_reset.add_argument("--remove", action="store_true")

    args = parser.parse_args()
    root = Path(args.root)
    if args.cmd == "init":
        return cmd_init(root, args.profile, args.force)
    if args.cmd == "status":
        return cmd_status(root)
    if args.cmd == "detect-skills":
        return cmd_detect_skills(root, args.json)
    if args.cmd == "set-phase":
        return cmd_set_phase(root, args.phase, args.status, args.approve_gate, args.note)
    if args.cmd == "git-ignore":
        return cmd_git_ignore(root, args.mode)
    if args.cmd == "reset":
        return cmd_reset(root, args.remove)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

