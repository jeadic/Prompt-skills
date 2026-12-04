#!/usr/bin/env python3
"""Cross-platform installer for Prompt-skills (Windows, macOS, Linux)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
PLUGINS_DIR = REPO_ROOT / "plugins"


def get_target_paths(cwd: Path) -> dict[str, Path]:
    """Return skill installation directories keyed by AI target name."""
    home = Path.home()
    return {
        "antigravity": home / ".gemini" / "config" / "plugins.json",
        "claude": home / ".claude" / "skills",
        "cursor": home / ".cursor" / "skills",
        "codex": home / ".codex" / "skills",
        "gemini": home / ".gemini" / "skills",
        "windsurf": home / ".codeium" / "windsurf" / "skills",
        "opencode": home / ".config" / "opencode" / "skills",
        "agents": home / ".agents" / "skills",
        "project": cwd / ".agents" / "skills",
    }


GLOBAL_TARGETS = (
    "antigravity",
    "claude",
    "cursor",
    "codex",
    "gemini",
    "windsurf",
    "opencode",
    "agents",
)


def discover_categories() -> dict[str, list[Path]]:
    """Scan plugins/<category>/skills/<skill> and return sorted skill paths."""
    categories: dict[str, list[Path]] = {}
    if not PLUGINS_DIR.is_dir():
        return categories
    for cat_dir in sorted(p for p in PLUGINS_DIR.iterdir() if p.is_dir()):
        skills_dir = cat_dir / "skills"
        if not skills_dir.is_dir():
            continue
        skills = sorted(
            s for s in skills_dir.iterdir() if s.is_dir() and (s / "SKILL.md").is_file()
        )
        if skills:
            categories[cat_dir.name] = skills
    return categories


def is_link_or_junction(path: Path) -> bool:
    """Return True if path is a POSIX/Windows symlink or Windows directory junction."""
    if path.is_symlink():
        return True
    is_junction = getattr(path, "is_junction", None)
    return bool(is_junction and is_junction())


def remove_link_or_dir(path: Path) -> None:
    """Safely remove a symlink, Windows junction, or directory without following links."""
    if path.is_symlink():
        path.unlink()
    elif getattr(path, "is_junction", lambda: False)():
        path.rmdir()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def create_dir_link(dest: Path, src: Path) -> str:
    """Link dest -> src using symlink (or NTFS junction on Windows). Returns link type."""
    if os.name == "nt":
        try:
            os.symlink(src, dest, target_is_directory=True)
            return "symlink"
        except OSError:
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dest), str(src)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
            return "junction"
    os.symlink(src, dest, target_is_directory=True)
    return "symlink"


def load_json_dict(path: Path) -> dict:
    """Read a JSON object from path, or return an empty dict if missing."""
    if not path.is_file():
        return {}
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def normalize_path_str(path: Path) -> str:
    """Return resolved path string with forward slashes for cross-platform JSON configs."""
    return path.resolve().as_posix()


def configure_antigravity(
    plugins_json: Path,
    selected_categories: list[str],
    all_categories: dict[str, list[Path]],
    uninstall: bool,
    dry_run: bool,
) -> None:
    """Register or remove Prompt-skills/plugins in Antigravity's plugins.json."""
    data = load_json_dict(plugins_json)
    entries = data.get("entries", [])
    if not isinstance(entries, list):
        raise ValueError(f"'entries' in {plugins_json} must be a list")

    plugins_path_norm = normalize_path_str(PLUGINS_DIR)
    filtered = [
        e
        for e in entries
        if not (
            isinstance(e, dict)
            and normalize_path_str(Path(e.get("path", "")).expanduser()) == plugins_path_norm
        )
    ]

    if uninstall:
        if len(filtered) == len(entries):
            print(f"[antigravity] Not registered in {plugins_json}")
            return
        data["entries"] = filtered
        action = "Removed entry from"
    else:
        entry: dict[str, object] = {"path": plugins_path_norm}
        excluded = sorted(set(all_categories) - set(selected_categories))
        if excluded:
            entry["exclude"] = excluded
        filtered.append(entry)
        data["entries"] = filtered
        action = "Registered in"

    if dry_run:
        print(f"[antigravity][dry-run] {action} {plugins_json}: {json.dumps(data)}")
        return

    plugins_json.parent.mkdir(parents=True, exist_ok=True)
    plugins_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"[antigravity] {action} {plugins_json}")


def install_flat_target(
    target_name: str,
    target_dir: Path,
    skills: list[Path],
    mode: str,
    force: bool,
    uninstall: bool,
    dry_run: bool,
) -> None:
    """Install or uninstall skills flat inside <target_dir>/<skill-name>."""
    if not uninstall and not dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)

    repo_resolved = REPO_ROOT.resolve()
    for skill_src in skills:
        dest = target_dir / skill_src.name
        exists = dest.exists() or is_link_or_junction(dest)

        if uninstall:
            if not exists:
                continue
            points_to_repo = is_link_or_junction(dest) and (
                repo_resolved in dest.resolve().parents or dest.resolve() == repo_resolved
            )
            if not points_to_repo and not force:
                print(f"[{target_name}] Skip {skill_src.name} (not a Prompt-skills link; use --force)")
                continue
            print(f"[{target_name}] {'[dry-run] ' if dry_run else ''}Remove {dest}")
            if not dry_run:
                remove_link_or_dir(dest)
            continue

        if exists:
            already_ours = is_link_or_junction(dest) and dest.resolve() == skill_src.resolve()
            if already_ours and mode == "link":
                print(f"[{target_name}] OK (linked) {skill_src.name}")
                continue
            if not force and not is_link_or_junction(dest):
                print(f"[{target_name}] Skip {skill_src.name} (exists; use --force to overwrite)")
                continue
            if not dry_run:
                remove_link_or_dir(dest)

        if dry_run:
            print(f"[{target_name}][dry-run] {mode} {dest} <- {skill_src}")
            continue

        if mode == "link":
            try:
                kind = create_dir_link(dest, skill_src)
                print(f"[{target_name}] Linked ({kind}) {skill_src.name} -> {dest}")
                continue
            except OSError as exc:
                print(f"[{target_name}] Link failed for {skill_src.name} ({exc}); falling back to copy")

        shutil.copytree(skill_src, dest)
        print(f"[{target_name}] Copied {skill_src.name} -> {dest}")


def parse_csv_list(values: list[str] | None) -> list[str]:
    """Flatten comma-separated CLI option lists while preserving order."""
    if not values:
        return []
    out: list[str] = []
    for item in values:
        for part in item.split(","):
            part = part.strip()
            if part and part not in out:
                out.append(part)
    return out


def prompt_targets(available: list[str]) -> list[str]:
    """Prompt interactively for target AIs when run without --target in a TTY."""
    print("Available targets: all, " + ", ".join(available))
    raw = input("Targets to install [all]: ").strip()
    if not raw:
        return ["all"]
    return parse_csv_list([raw])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install Prompt-skills for Antigravity, Claude Code, Cursor, Codex, Gemini CLI, etc."
    )
    parser.add_argument(
        "-t",
        "--target",
        action="append",
        help="Target AI(s): all, antigravity, claude, cursor, codex, gemini, windsurf, opencode, agents, project.",
    )
    parser.add_argument(
        "-c",
        "--categories",
        action="append",
        help="Category filter (comma-separated), e.g. workflow,tools,design.",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=("link", "copy"),
        default="link",
        help="link (symlink/junction, updates via git pull) or copy (standalone files). Default: link.",
    )
    parser.add_argument("-f", "--force", action="store_true", help="Overwrite existing non-link skill directories.")
    parser.add_argument("--uninstall", action="store_true", help="Remove installed skills/plugin entries.")
    parser.add_argument("--list", action="store_true", help="List available categories and skills.")
    parser.add_argument("--dry-run", action="store_true", help="Show planned actions without writing.")
    parser.add_argument("-y", "--yes", action="store_true", help="Non-interactive mode (default target: all).")
    args = parser.parse_args()

    categories = discover_categories()
    if not categories:
        print(f"Error: no skills found under {PLUGINS_DIR}", file=sys.stderr)
        return 1

    if args.list:
        for cat, skills in categories.items():
            names = ", ".join(s.name for s in skills)
            print(f"{cat}: {names}")
        return 0

    selected_cats = parse_csv_list(args.categories) or list(categories)
    unknown_cats = [c for c in selected_cats if c not in categories]
    if unknown_cats:
        print(f"Error: unknown categories: {', '.join(unknown_cats)}", file=sys.stderr)
        return 1

    target_paths = get_target_paths(Path.cwd())
    raw_targets = parse_csv_list(args.target)
    if not raw_targets:
        if args.yes or not sys.stdin.isatty():
            raw_targets = ["all"]
        else:
            raw_targets = prompt_targets(list(target_paths))

    targets: list[str] = []
    for t in raw_targets:
        if t == "all":
            for gt in GLOBAL_TARGETS:
                if gt not in targets:
                    targets.append(gt)
        elif t in target_paths:
            if t not in targets:
                targets.append(t)
        else:
            print(f"Error: unknown target '{t}'", file=sys.stderr)
            return 1

    selected_skills = [s for c in selected_cats for s in categories[c]]

    for target in targets:
        if target == "antigravity":
            configure_antigravity(
                target_paths["antigravity"],
                selected_cats,
                categories,
                args.uninstall,
                args.dry_run,
            )
        else:
            install_flat_target(
                target,
                target_paths[target],
                selected_skills,
                args.mode,
                args.force,
                args.uninstall,
                args.dry_run,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
