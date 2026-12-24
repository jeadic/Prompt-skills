#!/usr/bin/env python3
"""Detect installed security audit skills across standard agent skill directories."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

AUDIT_SKILLS = (
    "deep-security-audit",
    "security-audit",
    "code-security-audit",
    "comment-security-audit",
)

PUBLIC_REPO = "https://github.com/jeadic/Prompt-skills"


def default_search_roots(cwd: Path | None = None) -> list[Path]:
    base = cwd or Path.cwd()
    home = Path.home()
    return [
        base / ".agents" / "skills",
        base / "plugins" / "security" / "skills",
        home / ".agents" / "skills",
        home / ".gemini" / "config" / "skill-repos" / "Prompt-skills" / "plugins" / "security" / "skills",
        home / ".gemini" / "config" / "skills",
        home / ".claude" / "skills",
        home / ".codex" / "skills",
    ]


def detect_audit_skills(search_roots: list[Path]) -> dict[str, object]:
    found: dict[str, str] = {}
    for root in search_roots:
        if not root.is_dir():
            continue
        for skill in AUDIT_SKILLS:
            if skill in found:
                continue
            skill_md = root / skill / "SKILL.md"
            if skill_md.is_file():
                found[skill] = str(skill_md)

    missing = [s for s in AUDIT_SKILLS if s not in found]
    return {
        "installed": found,
        "missing": missing,
        "suggested_repo": PUBLIC_REPO if missing else None,
    }


def run_self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "skills"
        (root / "security-audit").mkdir(parents=True)
        (root / "security-audit" / "SKILL.md").write_text("---\nname: security-audit\n---\n", encoding="utf-8")

        res = detect_audit_skills([root])
        assert "security-audit" in res["installed"], "Expected security-audit to be detected"
        assert "deep-security-audit" in res["missing"], "Expected deep-security-audit to be missing"
        assert res["suggested_repo"] == PUBLIC_REPO, "Expected suggested_repo when skills are missing"

        for skill in AUDIT_SKILLS:
            d = root / skill
            d.mkdir(exist_ok=True)
            (d / "SKILL.md").write_text(f"---\nname: {skill}\n---\n", encoding="utf-8")
        res_full = detect_audit_skills([root])
        assert res_full["missing"] == [], "Expected no missing skills"
        assert res_full["suggested_repo"] is None, "Expected suggested_repo=None when all installed"
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Check installed security audit skills.")
    parser.add_argument("--json", action="store_true", help="Output JSON result.")
    parser.add_argument("--self-test", action="store_true", help="Run internal self-test and exit.")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    result = detect_audit_skills(default_search_roots())
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("Installed:", ", ".join(result["installed"].keys()) or "none")
        print("Missing:", ", ".join(result["missing"]) or "none")
        if result["suggested_repo"]:
            print(f"Install missing skills from: {result['suggested_repo']} (stage with /skill-guard first)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
