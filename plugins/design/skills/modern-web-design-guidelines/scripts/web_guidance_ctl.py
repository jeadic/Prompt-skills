#!/usr/bin/env python3
"""Offline-first CLI for modern-web-design-guidelines (stdlib Python)."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GUIDES_DIR = Path(__file__).resolve().parents[1] / "references" / "guides"
WORD_RE = re.compile(r"[a-z0-9@:_-]+")


def _configure_stdio() -> None:
    """Ensure UTF-8 output on Windows consoles without crashing on Unicode symbols."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _stem(tok: str) -> str:
    """Lightweight suffix normalization so plurals match singulars (query <-> queries)."""
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 4 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def iter_guides(category: str | None = None) -> list[tuple[str, str, Path]]:
    """Return sorted list of (category, id, path) for vendored guide files."""
    if not GUIDES_DIR.is_dir():
        return []
    items: list[tuple[str, str, Path]] = []
    for path in sorted(GUIDES_DIR.rglob("*.md")):
        rel = path.relative_to(GUIDES_DIR).as_posix()
        parts = rel.split("/", 1)
        cat = parts[0] if len(parts) > 1 else "general"
        if category and cat != category:
            continue
        guide_id = rel[:-3]
        items.append((cat, guide_id, path))
    return items


def extract_meta(path: Path) -> tuple[str, list[str], str, str]:
    """Return (title, headings, summary, full_text) for a guide."""
    text = path.read_text(encoding="utf-8", errors="replace")
    title = path.stem.replace("-", " ").title()
    headings: list[str] = []
    summary_lines: list[str] = []
    in_code = False

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if line.startswith("# ") and not headings:
            title = line[2:].strip()
            continue
        if line.startswith("#"):
            headings.append(line.lstrip("# ").strip())
            continue
        if line and not summary_lines and not line.startswith(("|", "<!--", "---")):
            summary_lines.append(line)
        elif summary_lines and line and len(" ".join(summary_lines)) < 160 and not line.startswith(("|", "<!--", "#")):
            summary_lines.append(line)
        elif summary_lines and not line:
            break

    summary = " ".join(summary_lines)[:180]
    return title, headings, summary, text


def cmd_list(category: str | None) -> int:
    """List categories with counts, or list all guides in a category."""
    guides = iter_guides(category)
    if not GUIDES_DIR.is_dir():
        print(f"ERROR: guides directory missing: {GUIDES_DIR}", file=sys.stderr)
        return 2
    if category:
        if not guides:
            print(f"ERROR: no guides found for category '{category}'", file=sys.stderr)
            return 1
        for _, gid, path in guides:
            title, _, _, _ = extract_meta(path)
            print(f"{gid}\t{title}")
        return 0

    counts: dict[str, int] = {}
    for cat, _, _ in guides:
        counts[cat] = counts.get(cat, 0) + 1
    for cat in sorted(counts):
        print(f"{cat}\t{counts[cat]}")
    print(f"TOTAL\t{len(guides)}")
    return 0


def score_guide(tokens: list[str], query_l: str, gid: str, title: str, headings: list[str], summary: str, text: str) -> int:
    """Rank guide relevance across id, title, headings, summary, and body."""
    gid_l = gid.lower()
    title_l = title.lower()
    headings_l = " ".join(headings).lower()
    summary_l = summary.lower()
    body_l = text.lower()

    gid_stems = {_stem(t) for t in WORD_RE.findall(gid_l)}
    title_stems = {_stem(t) for t in WORD_RE.findall(title_l)}
    head_stems = {_stem(t) for t in WORD_RE.findall(headings_l)}

    score = 0
    if query_l in gid_l or query_l in title_l:
        score += 40
    if query_l in headings_l:
        score += 20
    if query_l in summary_l:
        score += 12

    matched_tokens = 0
    for tok in tokens:
        st = _stem(tok)
        hit = False
        if tok in gid_l or st in gid_stems:
            score += 14
            hit = True
        if tok in title_l or st in title_stems:
            score += 12
            hit = True
        if tok in headings_l or st in head_stems:
            score += 6
            hit = True
        if tok in summary_l or (st != tok and st in summary_l):
            score += 4
            hit = True
        occ = body_l.count(tok) or (body_l.count(st) if st != tok else 0)
        if occ:
            score += min(occ, 6)
            hit = True
        if hit:
            matched_tokens += 1

    if tokens and matched_tokens == len(tokens):
        score += 15
    return score


def cmd_search(query: str, category: str | None, limit: int) -> int:
    """Search vendored guides by keywords without network or Node.js."""
    guides = iter_guides(category)
    if not guides:
        print("[]")
        return 0
    query_l = query.strip().lower()
    tokens = [t for t in WORD_RE.findall(query_l) if len(t) > 1]
    if not tokens and query_l:
        tokens = [query_l]

    ranked: list[tuple[int, str, str, str]] = []
    for _, gid, path in guides:
        title, headings, summary, text = extract_meta(path)
        s = score_guide(tokens, query_l, gid, title, headings, summary, text)
        if s > 0:
            ranked.append((s, gid, title, summary))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    top = ranked[: max(1, limit)]
    if not top:
        print("NO_MATCHES: rephrase with HTML/CSS/DOM feature nouns or run `list`.")
        return 0

    for s, gid, title, summary in top:
        print(f"[{s}] {gid} — {title}")
        if summary:
            print(f"    {summary}")
    return 0


def resolve_guide_id(raw_id: str) -> Path | None:
    """Resolve `category/slug` or bare `slug` safely inside GUIDES_DIR."""
    clean = raw_id.strip().replace("\\", "/").removesuffix(".md").lstrip("/")
    if not clean or ".." in clean.split("/"):
        return None
    direct = (GUIDES_DIR / f"{clean}.md").resolve()
    try:
        direct.relative_to(GUIDES_DIR.resolve())
    except ValueError:
        return None
    if direct.is_file():
        return direct

    matches = [p for _, gid, p in iter_guides() if gid.endswith(f"/{clean}") or gid == clean]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        opts = ", ".join(m.relative_to(GUIDES_DIR).as_posix()[:-3] for m in matches)
        print(f"AMBIGUOUS '{raw_id}': choose one of: {opts}", file=sys.stderr)
        return None
    return None


def cmd_retrieve(ids_csv: str) -> int:
    """Print full Markdown content for one or more comma-separated guide IDs."""
    raw_ids = [part.strip() for part in ids_csv.split(",") if part.strip()]
    if not raw_ids:
        print("ERROR: provide at least one guide ID.", file=sys.stderr)
        return 1

    rc = 0
    for idx, raw_id in enumerate(raw_ids):
        path = resolve_guide_id(raw_id)
        if not path:
            print(f"NOT_FOUND: {raw_id}", file=sys.stderr)
            rc = 1
            continue
        if idx > 0:
            print("\n" + "=" * 72 + "\n")
        rel_id = path.relative_to(GUIDES_DIR).as_posix()[:-3]
        print(f"<!-- GUIDE: {rel_id} -->")
        print(path.read_text(encoding="utf-8", errors="replace").rstrip())
    return rc


def cmd_legacy_scan(target: str, as_json: bool) -> int:
    """Run optional upstream `legacy-scan` via bunx/npx when explicitly requested."""
    cmd: list[str] | None = None
    if shutil.which("bunx"):
        cmd = ["bunx", "modern-web-guidance@latest", "legacy-scan", target]
    elif shutil.which("npx") or (os.name == "nt" and shutil.which("npx.cmd")):
        npx_bin = "npx.cmd" if (os.name == "nt" and shutil.which("npx.cmd")) else "npx"
        cmd = [npx_bin, "-y", "modern-web-guidance@latest", "legacy-scan", target]

    if not cmd:
        print(
            "ERROR: `legacy-scan` requires `bunx` or `npx` (Node >= 22). "
            "Use offline `search` + `retrieve` instead.",
            file=sys.stderr,
        )
        return 2

    if as_json:
        cmd.append("--json")
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Offline modern-web-design-guidelines helper.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list")
    p_list.add_argument("-c", "--category", help="List guides within a single category.")

    p_search = sub.add_parser("search")
    p_search.add_argument("query", help="2-5 word HTML/CSS/DOM/web platform query.")
    p_search.add_argument("-c", "--category", help="Restrict search to one category.")
    p_search.add_argument("-n", "--limit", type=int, default=8)

    p_ret = sub.add_parser("retrieve")
    p_ret.add_argument("ids", help="Guide ID or comma-separated IDs (e.g. visual-design/dark-mode).")

    p_scan = sub.add_parser("legacy-scan")
    p_scan.add_argument("target", nargs="?", default=".")
    p_scan.add_argument("--json", action="store_true")

    args = parser.parse_args()
    if args.cmd == "list":
        return cmd_list(args.category)
    if args.cmd == "search":
        return cmd_search(args.query, args.category, args.limit)
    if args.cmd == "retrieve":
        return cmd_retrieve(args.ids)
    if args.cmd == "legacy-scan":
        return cmd_legacy_scan(args.target, args.json)
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)
