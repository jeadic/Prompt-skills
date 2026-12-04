#!/usr/bin/env python3
"""Search a Forgejo/Gitea instance (and local Prompt-skills repo) for SKILL.md files."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def detect_forgejo_url(explicit: str | None) -> str | None:
    """Resolve Forgejo base URL from CLI flag, env var, or git origin remote."""
    if explicit:
        return explicit.rstrip("/")
    env_url = os.environ.get("FORGEJO_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    repo_root = Path(__file__).resolve().parents[4]
    try:
        remote = subprocess.check_output(
            ["git", "-C", str(repo_root), "remote", "get-url", "origin"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        parsed = urllib.parse.urlparse(remote)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    except Exception:
        pass
    return None


def api_get(url: str, token: str | None) -> dict:
    """Perform a Forgejo API GET request."""
    headers = {"Accept": "application/json", "User-Agent": "Prompt-skills-find-skills"}
    if token:
        headers["Authorization"] = f"token {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def list_repo_skills(base_url: str, full_name: str, token: str | None) -> list[str]:
    """Return SKILL.md paths inside a Forgejo repository via git tree API."""
    url = f"{base_url}/api/v1/repos/{full_name}/git/trees/HEAD?recursive=1"
    try:
        data = api_get(url, token)
    except Exception:
        return []
    return [
        item["path"]
        for item in data.get("tree", [])
        if isinstance(item, dict) and str(item.get("path", "")).endswith("SKILL.md")
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Search Forgejo repos for SKILL.md skills.")
    parser.add_argument("query", help="Keyword to search (e.g. docker, seo, python).")
    parser.add_argument("--url", help="Forgejo base URL (default: $FORGEJO_URL or git origin).")
    parser.add_argument("--repo", help="Specific owner/repo to inspect directly.")
    args = parser.parse_args()

    base_url = detect_forgejo_url(args.url)
    if not base_url:
        print("Error: set --url or FORGEJO_URL (could not infer from git origin).", file=sys.stderr)
        return 1

    token = os.environ.get("FORGEJO_TOKEN") or os.environ.get("GITEA_TOKEN")
    q = args.query.lower()

    try:
        if args.repo:
            repos = [{"full_name": args.repo, "html_url": f"{base_url}/{args.repo}", "description": ""}]
        else:
            search_url = f"{base_url}/api/v1/repos/search?q={urllib.parse.quote(args.query)}&limit=20"
            repos = api_get(search_url, token).get("data", [])
            # Also search all accessible repos for SKILL.md matches if query returned none
            if not repos:
                all_url = f"{base_url}/api/v1/repos/search?limit=50"
                repos = api_get(all_url, token).get("data", [])
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            print(
                f"Auth required ({exc.code}) for {base_url}/api/v1. "
                "Set FORGEJO_TOKEN env var to search Forgejo via API.",
                file=sys.stderr,
            )
            return 2
        print(f"Forgejo API error {exc.code}: {exc.reason}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Forgejo connection error: {exc}", file=sys.stderr)
        return 1

    matches: list[str] = []
    for repo in repos:
        full_name = repo.get("full_name", "")
        if not full_name:
            continue
        skill_paths = list_repo_skills(base_url, full_name, token)
        for sp in skill_paths:
            if q in sp.lower() or q in full_name.lower() or q in str(repo.get("description", "")).lower():
                matches.append(f"{full_name}: {sp} ({base_url}/{full_name})")

    if not matches:
        print(f"No matching SKILL.md found on {base_url} for '{args.query}'.")
    else:
        print("\n".join(matches))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
