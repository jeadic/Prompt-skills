#!/usr/bin/env python3
"""Cross-platform wrapper for `memory-graf` (AST-only code graph via graphifyy)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

READONLY_SUBCOMMANDS = frozenset({
    "def",
    "callers",
    "callees",
    "chain",
    "importers",
    "tests",
    "outline",
    "query",
    "path",
    "explain",
    "affected",
    "god-nodes",
    "cycles",
})

INSTALL_HINT = "uv tool install graphifyy (or: pipx install graphifyy)"


def _can_import_graphify(py_cmd: list[str]) -> bool:
    """Return True if the given Python invocation can import `graphify`."""
    try:
        proc = subprocess.run(
            [*py_cmd, "-c", "import graphify"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=10,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _tool_venv_python(base_dir: Path, pkg: str) -> Path:
    """Return expected venv Python path for uv/pipx tool directory."""
    if os.name == "nt":
        return base_dir / pkg / "Scripts" / "python.exe"
    return base_dir / pkg / "bin" / "python"


def resolve_graphify_cmd() -> list[str] | None:
    """Locate installed `graphify` binary or Python module without triggering downloads."""
    exe = shutil.which("graphify")
    if exe:
        return [exe]

    if shutil.which("uv"):
        try:
            proc = subprocess.run(
                ["uv", "tool", "dir"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                py_exe = _tool_venv_python(Path(proc.stdout.strip()), "graphifyy")
                if py_exe.is_file() and _can_import_graphify([str(py_exe)]):
                    return [str(py_exe), "-m", "graphify"]
        except (OSError, subprocess.SubprocessError):
            pass

    if shutil.which("pipx"):
        try:
            proc = subprocess.run(
                ["pipx", "environment", "--value", "PIPX_LOCAL_VENVS"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                py_exe = _tool_venv_python(Path(proc.stdout.strip()), "graphifyy")
                if py_exe.is_file() and _can_import_graphify([str(py_exe)]):
                    return [str(py_exe), "-m", "graphify"]
        except (OSError, subprocess.SubprocessError):
            pass

    candidates: list[list[str]] = [[sys.executable]]
    if os.name == "nt" and shutil.which("py"):
        candidates.append(["py", "-3"])
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found:
            candidates.append([found])

    seen: set[tuple[str, ...]] = set()
    for py_cmd in candidates:
        key = tuple(py_cmd)
        if key in seen:
            continue
        seen.add(key)
        if _can_import_graphify(py_cmd):
            return [*py_cmd, "-m", "graphify"]

    return None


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


def _graph_out_rel(root: Path) -> str:
    """Return normalized relative graphify output dir name when inside project root."""
    out_override = os.environ.get("GRAPHIFY_OUT", "").strip()
    if not out_override:
        return "graphify-out"
    p = Path(out_override)
    if not p.is_absolute():
        return p.as_posix().strip("/") or "graphify-out"
    try:
        return p.resolve().relative_to(root.resolve()).as_posix().strip("/") or "graphify-out"
    except ValueError:
        return p.name or "graphify-out"


def _normalized_ignore_lines(path: Path) -> set[str]:
    """Return normalized lines from a gitignore/exclude file."""
    return {
        line.strip().lstrip("/").rstrip("/")
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def detect_git_mode(root: Path) -> str:
    """Detect whether graphify-out/ is in .gitignore, .git/info/exclude, or tracked."""
    res = root.resolve()
    target = _graph_out_rel(res)
    gi = res / ".gitignore"
    if gi.is_file() and target in _normalized_ignore_lines(gi):
        return "gitignore"
    excl = resolve_git_exclude(res)
    if excl and excl.is_file() and target in _normalized_ignore_lines(excl):
        return "exclude"
    if (res / ".git").exists():
        try:
            proc = subprocess.run(
                ["git", "-C", str(res), "check-ignore", "-q", f"{target}/"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if proc.returncode == 0:
                return "ignored"
        except OSError:
            pass
        return "tracked"
    return "non-git"


def append_ignore_entry(ignore_file: Path, entry: str) -> bool:
    """Idempotently add entry to gitignore/exclude file; returns True if modified."""
    if ignore_file.is_file() and entry.lstrip("/").rstrip("/") in _normalized_ignore_lines(ignore_file):
        return False
    existing = ignore_file.read_text(encoding="utf-8") if ignore_file.is_file() else ""
    ignore_file.parent.mkdir(parents=True, exist_ok=True)
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    ignore_file.write_text(f"{existing}{prefix}{entry}\n", encoding="utf-8")
    return True


def graph_json_path(root: Path) -> Path:
    """Return canonical graphify-out/graph.json path under project root."""
    out_override = os.environ.get("GRAPHIFY_OUT", "").strip()
    if out_override:
        p = Path(out_override)
        return (p if p.is_absolute() else root.resolve() / p) / "graph.json"
    return root.resolve() / "graphify-out" / "graph.json"


def _graph_summary(gp: Path) -> str:
    """Return concise node/edge/mtime summary for graph.json."""
    stat = gp.stat()
    mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
    try:
        data = json.loads(gp.read_text(encoding="utf-8", errors="replace"))
        nodes = len(data.get("nodes") or [])
        edges = len(data.get("links") or data.get("edges") or [])
        return f"OK: {gp} ({nodes} nodes, {edges} edges, updated {mtime})"
    except Exception:
        return f"OK: {gp} ({stat.st_size} bytes, updated {mtime})"


def cmd_status(root: Path) -> int:
    """Print runner, graph, memory.md, and Git ignore status."""
    res = root.resolve()
    runner = resolve_graphify_cmd()
    if runner:
        print(f"RUNNER: OK ({' '.join(runner)})")
    else:
        print(f"RUNNER: MISSING (install: {INSTALL_HINT})")

    gp = graph_json_path(res)
    if gp.is_file():
        print(f"GRAPH: {_graph_summary(gp)}")
    else:
        print(f"GRAPH: MISSING ({gp})")

    mem = res / ".agents" / "memory.md"
    if mem.is_file():
        print(f"MEMORY: PRESENT ({mem}, {mem.stat().st_size}/3072 bytes)")
    else:
        print(f"MEMORY: MISSING ({mem})")

    print(f"GIT_IGNORE: {detect_git_mode(res)}")
    return 0


def cmd_git_ignore(root: Path, mode: str) -> int:
    """Apply track, gitignore, or exclude preference for graphify-out/."""
    entry = f"{_graph_out_rel(root)}/"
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


def _require_runner() -> list[str] | None:
    """Return resolved graphify command or print install hint to stderr."""
    runner = resolve_graphify_cmd()
    if not runner:
        print(f"ERROR: graphifyy not installed. Install with: {INSTALL_HINT}", file=sys.stderr)
        return None
    return runner


def _run_graphify(runner: list[str], args: list[str], cwd: Path) -> int:
    """Execute graphify subcommand inside project root."""
    proc = subprocess.run([*runner, *args], cwd=str(cwd), check=False)
    return proc.returncode


def cmd_build(
    root: Path,
    docs: bool,
    no_cluster: bool,
    viz: bool,
    force: bool,
    backend: str | None,
    model: str | None,
) -> int:
    """Build structural graph (AST-only by default; --docs enables semantic pass)."""
    runner = _require_runner()
    if not runner:
        return 2
    res = root.resolve()
    args = ["extract", "."]
    if not docs:
        args.append("--code-only")
    if no_cluster:
        args.append("--no-cluster")
    if force:
        args.append("--force")
    if backend:
        args.extend(["--backend", backend])
    if model:
        args.extend(["--model", model])

    rc = _run_graphify(runner, args, res)
    if rc != 0:
        return rc
    if viz:
        return _run_graphify(runner, ["export", "html"], res)
    return 0


def cmd_update(root: Path, force: bool, no_cluster: bool) -> int:
    """Incrementally refresh AST code graph with zero LLM tokens."""
    runner = _require_runner()
    if not runner:
        return 2
    args = ["update", "."]
    if force:
        args.append("--force")
    if no_cluster:
        args.append("--no-cluster")
    return _run_graphify(runner, args, root.resolve())


def cmd_lookup(root: Path, subcmd: str, extra_args: list[str]) -> int:
    """Run a read-only structural query against existing graphify-out/graph.json."""
    res = root.resolve()
    gp = graph_json_path(res)
    if not gp.is_file():
        print(
            f"ERROR: {gp} not found. Run `build --root \"{res}\"` first.",
            file=sys.stderr,
        )
        return 4
    runner = _require_runner()
    if not runner:
        return 2
    return _run_graphify(runner, [subcmd, *extra_args], res)


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage and query AST-only code graphs via graphifyy.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_status = sub.add_parser("status")
    p_status.add_argument("--root", default=".")

    p_git = sub.add_parser("git-ignore")
    p_git.add_argument("--root", default=".")
    p_git.add_argument("--mode", choices=("track", "gitignore", "exclude"), required=True)

    p_build = sub.add_parser("build")
    p_build.add_argument("--root", default=".")
    p_build.add_argument("--docs", action="store_true", help="Enable semantic extraction for docs/images.")
    p_build.add_argument("--no-cluster", action="store_true")
    p_build.add_argument("--viz", action="store_true", help="Also export graph.html.")
    p_build.add_argument("--force", action="store_true")
    p_build.add_argument("--backend")
    p_build.add_argument("--model")

    p_update = sub.add_parser("update")
    p_update.add_argument("--root", default=".")
    p_update.add_argument("--force", action="store_true")
    p_update.add_argument("--no-cluster", action="store_true")

    p_lookup = sub.add_parser("lookup")
    p_lookup.add_argument("--root", default=".")
    p_lookup.add_argument("subcommand", choices=sorted(READONLY_SUBCOMMANDS))
    p_lookup.add_argument("args", nargs=argparse.REMAINDER)

    args = parser.parse_args()
    root = Path(args.root)
    if args.cmd == "status":
        return cmd_status(root)
    if args.cmd == "git-ignore":
        return cmd_git_ignore(root, args.mode)
    if args.cmd == "build":
        return cmd_build(root, args.docs, args.no_cluster, args.viz, args.force, args.backend, args.model)
    if args.cmd == "update":
        return cmd_update(root, args.force, args.no_cluster)
    if args.cmd == "lookup":
        extra = list(args.args)
        if extra and extra[0] == "--":
            extra = extra[1:]
        return cmd_lookup(root, args.subcommand, extra)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

