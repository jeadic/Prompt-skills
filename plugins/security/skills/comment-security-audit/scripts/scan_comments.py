#!/usr/bin/env python3
"""Scan source code comments for credentials, tokens, internal URLs, and risky notes."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "target",
    "vendor",
}

TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs",
    ".html", ".htm", ".xml", ".svg", ".css", ".scss",
    ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd",
    ".yml", ".yaml", ".toml", ".ini", ".conf", ".env",
    ".go", ".rs", ".java", ".kt", ".c", ".cc", ".cpp", ".h", ".hpp", ".cs",
    ".php", ".rb", ".sql", ".md", ".txt", ".jsonc",
}

RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    (
        "HIGH",
        "token_or_key",
        "Potential API key, token, or private key in comment",
        re.compile(
            r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----"
            r"|ghp_[A-Za-z0-9]{20,}"
            r"|github_pat_[A-Za-z0-9_]{20,}"
            r"|glpat-[A-Za-z0-9_-]{16,}"
            r"|sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}"
            r"|AKIA[0-9A-Z]{16}"
            r"|AIza[0-9A-Za-z_-]{30,}"
            r"|Bearer\s+[A-Za-z0-9._-]{16,}"
            r"|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,})",
        ),
    ),
    (
        "HIGH",
        "credential",
        "Potential password, secret, or credential assignment in comment",
        re.compile(
            r"(?i)\b(?:pass(?:word|wd|phrase)?|contrase[nñ]a|clave|secret|api[_-]?key|access[_-]?token|auth[_-]?token|private[_-]?key|pin)\b"
            r"\s*(?:[:=]|is|es)\s*['\"]?[^\s'\"]{3,}",
        ),
    ),
    (
        "HIGH",
        "url_with_credentials",
        "URL containing embedded credentials or sensitive connection string",
        re.compile(
            r"(?i)(?:https?|ftp|ssh|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|jdbc)://[^\s/'\":]+:[^\s/@'\"]+@[^\s'\"]+"
        ),
    ),
    (
        "MEDIUM",
        "internal_host_or_ip",
        "Internal IP, private hostname, or webhook/service endpoint in comment",
        re.compile(
            r"(?i)(?:https?://(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|localhost|127\.0\.0\.1|[^\s/]+\.(?:local|internal|lan|intranet))(?::\d+)?[^\s'\"]*"
            r"|hooks\.slack\.com/services/[^\s'\"]+"
            r"|discord(?:app)?\.com/api/webhooks/[^\s'\"]+)"
        ),
    ),
    (
        "MEDIUM",
        "risky_note",
        "Risky security note (bypass, disabled verification, backdoor, or hardcoded auth)",
        re.compile(
            r"(?i)\b(?:bypass(?:es|ed|ing)?|backdoor|hardcoded|disable[ds]?\s+(?:ssl|tls|auth|verify|csrf|cors)|verify\s*=\s*false|insecure|temp(?:orary)?\s+(?:admin|password|cred)|test\s+account|skip\s+auth)\b"
        ),
    ),
    (
        "LOW",
        "external_url",
        "URL in comment (review for internal/unintended disclosure)",
        re.compile(r"https?://[^\s'\"<>)\]]+"),
    ),
    (
        "LOW",
        "security_todo",
        "Security-related TODO/FIXME/HACK note",
        re.compile(r"(?i)\b(?:TODO|FIXME|HACK|XXX)\b[^\n]*(?:auth|pass|token|secret|security|perm|cors|xss|sqli|vuln)"),
    ),
]

BENIGN_URL_HINTS = ("example.com", "example.org", "schemas.microsoft.com", "w3.org", "opensource.org", "spdx.org")


def mask_match(text: str) -> str:
    """Redact sensitive match before printing."""
    cleaned = text.strip()
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:3]}****{cleaned[-3:]}"


def extract_comment_segments(content: str, suffix: str) -> list[tuple[int, str]]:
    """Return (1-based line_num, comment_text) tuples from source text."""
    results: list[tuple[int, str]] = []
    lines = content.splitlines()
    in_block = False
    block_end = ""

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if in_block:
            results.append((idx, line))
            if block_end in line:
                in_block = False
            continue

        if "/*" in line and suffix not in {".py", ".sh", ".yml", ".yaml", ".toml"}:
            pos = line.find("/*")
            seg = line[pos:]
            results.append((idx, seg))
            if "*/" not in seg[2:]:
                in_block = True
                block_end = "*/"
            continue

        if "<!--" in line:
            pos = line.find("<!--")
            seg = line[pos:]
            results.append((idx, seg))
            if "-->" not in seg[4:]:
                in_block = True
                block_end = "-->"
            continue

        if suffix == ".py" and ('"""' in stripped or "'''" in stripped):
            delim = '"""' if '"""' in stripped else "'''"
            if stripped.startswith(delim):
                results.append((idx, line))
                if stripped.count(delim) == 1:
                    in_block = True
                    block_end = delim
                continue

        for marker in ("//", "#", "-- ") if suffix in {".sql", ".lua"} else ("//", "#"):
            if marker == "#" and suffix in {".html", ".htm", ".css", ".scss", ".js", ".ts", ".tsx", ".jsx", ".c", ".cpp", ".go", ".rs", ".java", ".cs"}:
                continue
            if marker == "//" and suffix in {".py", ".sh", ".bash", ".yml", ".yaml", ".toml", ".rb"}:
                continue
            pos = find_unquoted_marker(line, marker)
            if pos != -1:
                results.append((idx, line[pos:]))
                break

    return results


def find_unquoted_marker(line: str, marker: str) -> int:
    """Find comment marker outside single/double quotes and URLs."""
    in_single = False
    in_double = False
    i = 0
    while i <= len(line) - len(marker):
        ch = line[i]
        if ch == "\\" and (in_single or in_double):
            i += 2
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double and line.startswith(marker, i):
            if marker == "//" and i > 0 and line[i - 1] == ":":
                i += 1
                continue
            return i
        i += 1
    return -1


def scan_lines(file_label: str, segments: list[tuple[int, str]], include_low_urls: bool) -> list[dict]:
    """Apply security rules over extracted comment segments."""
    findings: list[dict] = []
    for line_no, text in segments:
        matched_spans: list[tuple[int, int]] = []
        for severity, category, message, pattern in RULES:
            if category == "external_url" and not include_low_urls:
                continue
            for m in pattern.finditer(text):
                if category == "external_url":
                    if any(b in m.group(0).lower() for b in BENIGN_URL_HINTS):
                        continue
                    if any(s <= m.start() and m.end() <= e for s, e in matched_spans):
                        continue
                matched_spans.append((m.start(), m.end()))
                findings.append(
                    {
                        "severity": severity,
                        "category": category,
                        "file": file_label,
                        "line": line_no,
                        "message": message,
                        "snippet": mask_match(m.group(0)),
                    }
                )
    return findings


def iter_files(target: Path) -> list[Path]:
    """Collect scannable text files under target."""
    if target.is_file():
        return [target]
    files: list[Path] = []
    for p in target.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and (p.suffix.lower() in TEXT_EXTENSIONS or p.name.startswith(".env")):
            files.append(p)
    return sorted(files)


def scan_git_diff(repo: Path, staged: bool) -> list[dict]:
    """Scan added lines from git diff."""
    cmd = ["git", "-C", str(repo), "diff", "--unified=0"]
    if staged:
        cmd.append("--cached")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    findings: list[dict] = []
    cur_file = "<diff>"
    cur_line = 0
    for raw in proc.stdout.splitlines():
        if raw.startswith("+++ b/"):
            cur_file = raw[6:]
        elif raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            cur_line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and not raw.startswith("+++"):
            text = raw[1:]
            suffix = Path(cur_file).suffix.lower()
            segs = extract_comment_segments(text, suffix)
            for _, seg in segs:
                findings.extend(scan_lines(cur_file, [(cur_line, seg)], include_low_urls=True))
            cur_line += 1
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit code comments for security leaks.")
    parser.add_argument("target", nargs="?", default=".", help="File or directory to scan.")
    parser.add_argument("--diff", action="store_true", help="Scan unstaged git diff added lines.")
    parser.add_argument("--staged", action="store_true", help="Scan staged git diff added lines.")
    parser.add_argument("--no-urls", action="store_true", help="Skip generic LOW external_url hits.")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    findings: list[dict] = []

    if args.diff or args.staged:
        findings = scan_git_diff(target, staged=args.staged)
    else:
        for f in iter_files(target):
            try:
                content = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            segs = extract_comment_segments(content, f.suffix.lower())
            findings.extend(scan_lines(str(f), segs, include_low_urls=not args.no_urls))

    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    findings.sort(key=lambda x: (order[x["severity"]], x["file"], x["line"]))

    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        if not findings:
            print("No suspicious items found in comments.")
        for item in findings:
            print(
                f"[{item['severity']}] {item['file']}:{item['line']} "
                f"({item['category']}) {item['message']} -> {item['snippet']}"
            )
    return 1 if any(f["severity"] == "HIGH" for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
