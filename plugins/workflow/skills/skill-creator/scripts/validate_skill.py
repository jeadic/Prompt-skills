#!/usr/bin/env python3
"""Deterministic structural validator for Agent Skills / Antigravity SKILL.md bundles."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)\s]*)?\)")
ABS_USER_PATH_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+(?:/[^\s`'\")>]+)?|/home/[A-Za-z0-9._-]+(?:/[^\s`'\")>]+)?|[A-Za-z]:\\\\Users\\\\[A-Za-z0-9._-]+(?:\\\\[^\s`'\")>]+)?)")
SECRET_RE = re.compile(
    r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_-]{16,}"
    r"|sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{30,})"
)


def parse_frontmatter(text: str) -> tuple[dict[str, str], int]:
    """Extract top-level YAML frontmatter keys (`name`, `description`) without PyYAML."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0

    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return {}, 0

    meta: dict[str, str] = {}
    fm_lines = lines[1:end_idx]
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">-", ">", "|-", "|"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                block.append(fm_lines[i].strip())
                i += 1
            meta[key] = " ".join(part for part in block if part)
            continue
        meta[key] = val.strip("\"'")
        i += 1
    return meta, end_idx + 1


def validate_skill(skill_dir: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a skill directory."""
    errors: list[str] = []
    warnings: list[str] = []
    skill_md = skill_dir / "SKILL.md"

    if not skill_md.is_file():
        return [f"Missing SKILL.md in {skill_dir}"], warnings

    text = skill_md.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    meta, body_start = parse_frontmatter(text)

    if body_start == 0:
        errors.append("SKILL.md: missing or unclosed YAML frontmatter (`---`)")
    else:
        name = meta.get("name", "")
        desc = meta.get("description", "")
        if not name:
            errors.append("SKILL.md: frontmatter missing `name`")
        else:
            if not KEBAB_RE.match(name):
                errors.append(f"SKILL.md: `name` ({name!r}) must be lowercase kebab-case")
            if name != skill_dir.name:
                errors.append(f"SKILL.md: `name` ({name!r}) != folder name ({skill_dir.name!r})")
        if not desc:
            errors.append("SKILL.md: frontmatter missing `description`")
        elif len(desc) < 25:
            warnings.append("SKILL.md: `description` is very short (< 25 chars); may under-trigger")

    if len(lines) > 120:
        warnings.append(f"SKILL.md: {len(lines)} lines (> 120); consider moving details to references/")

    in_fence = False
    for idx, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in MD_LINK_RE.finditer(line):
            target = match.group(1)
            if target.startswith(("http://", "https://", "mailto:", "file://", "customization://", "conversation://")):
                continue
            resolved = (skill_dir / target).resolve()
            if not resolved.exists():
                errors.append(f"SKILL.md:{idx}: broken relative link `{target}`")

    for file_path in sorted(skill_dir.rglob("*")):
        if not file_path.is_file():
            continue
        rel = file_path.relative_to(skill_dir)
        if rel.as_posix() == "scripts/validate_skill.py":
            continue
        content = file_path.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(content.splitlines(), start=1):
            if SECRET_RE.search(line):
                errors.append(f"{rel}:{idx}: potential hardcoded secret/key pattern")
            if ABS_USER_PATH_RE.search(line):
                warnings.append(f"{rel}:{idx}: hardcoded user-specific path")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate one or more skill directories.")
    parser.add_argument("paths", nargs="+", help="Skill directory (contains SKILL.md) or parent containing skills")
    args = parser.parse_args()

    targets: list[Path] = []
    for raw in args.paths:
        p = Path(raw).resolve()
        if (p / "SKILL.md").is_file():
            targets.append(p)
        elif p.is_dir():
            found = sorted(m.parent for m in p.rglob("SKILL.md"))
            targets.extend(found if found else [p])
        else:
            print(f"ERROR: path not found: {raw}", file=sys.stderr)
            return 2

    total_errors = 0
    for skill_dir in targets:
        errors, warnings = validate_skill(skill_dir)
        status = "FAIL" if errors else ("WARN" if warnings else "PASS")
        print(f"[{status}] {skill_dir.name}")
        for err in errors:
            print(f"  ERROR: {err}")
        for warn in warnings:
            print(f"  WARN:  {warn}")
        total_errors += len(errors)

    return 1 if total_errors > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
