#!/usr/bin/env python3
"""Deterministic static pre-scanner for credential, crypto, DB, and AppSec risks."""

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

SCAN_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".cs", ".php", ".rb", ".sql",
    ".yml", ".yaml", ".toml", ".ini", ".conf", ".json", ".env",
    ".sh", ".bash", ".ps1",
}

RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    (
        "CRITICAL",
        "hardcoded_secret",
        "Potential hardcoded secret, token, or private key",
        re.compile(
            r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----"
            r"|ghp_[A-Za-z0-9]{20,}"
            r"|github_pat_[A-Za-z0-9_]{20,}"
            r"|glpat-[A-Za-z0-9_-]{16,}"
            r"|sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}"
            r"|AKIA[0-9A-Z]{16}"
            r"|AIza[0-9A-Za-z_-]{30,}"
            r"|(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^/\s'\"]+:[^@\s'\"]+@[^\s'\"]+)"
        ),
    ),
    (
        "CRITICAL",
        "plaintext_credential_assign",
        "Hardcoded password/secret assignment or insecure fallback default",
        re.compile(
            r"(?i)(?:\b(?:db_pass(?:word)?|password|passwd|secret_key|jwt_secret|api_secret|master_key|encryption_key|private_key)\b\s*=\s*['\"][^'\"$\{\}]{4,}['\"]"
            r"|getenv\([^,]+,\s*['\"][^'\"]{3,}['\"]\s*\))"
        ),
    ),
    (
        "HIGH",
        "weak_crypto",
        "Weak hashing/cipher primitive (MD5/SHA1/ECB/static-IV or non-CSPRNG)",
        re.compile(
            r"(?i)(?:hashlib\.(?:md5|sha1)\s*\("
            r"|createHash\(\s*['\"](?:md5|sha1)['\"]\s*\)"
            r"|MODE_ECB|AES/ECB"
            r"|(?:DES|RC4)\."
            r"|Math\.random\(\))"
        ),
    ),
    (
        "HIGH",
        "sql_injection_risk",
        "Potential dynamic SQL interpolation (use parameterized queries)",
        re.compile(
            r"(?i)(?:\b(?:execute|executemany|query|raw)\s*\(\s*(?:f['\"]|['\"][^'\"]*(?:SELECT|INSERT|UPDATE|DELETE)[^'\"]*['\"]\s*[+%])"
            r"|(?:SELECT|INSERT|UPDATE|DELETE)\b[^\n;]*\$\{[^}]+\})"
        ),
    ),
    (
        "HIGH",
        "unsafe_exec_or_deserialization",
        "Unsafe command execution or deserialization (shell=True, eval, pickle, yaml.load)",
        re.compile(
            r"(?i)(?:shell\s*=\s*True"
            r"|pickle\.loads?\("
            r"|yaml\.load\([^)]*(?!Loader\s*=\s*yaml\.SafeLoader)"
            r"|child_process\.exec\()"
        ),
    ),
    (
        "HIGH",
        "tls_disabled",
        "TLS/SSL certificate verification disabled",
        re.compile(
            r"(?i)(?:verify\s*=\s*False"
            r"|rejectUnauthorized\s*:\s*false"
            r"|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0"
            r"|InsecureSkipVerify\s*:\s*true"
            r"|sslmode\s*=\s*disable)"
        ),
    ),
    (
        "MEDIUM",
        "exposed_db_or_weak_compose",
        "DB port exposed or empty password / allow-all auth in config",
        re.compile(
            r"(?i)(?:['\"]?(?:5432|3306|27017|6379):(?:5432|3306|27017|6379)['\"]?"
            r"|POSTGRES_HOST_AUTH_METHOD\s*[:=]\s*['\"]?trust"
            r"|ALLOW_EMPTY_PASSWORD\s*[:=]\s*['\"]?yes)"
        ),
    ),
    (
        "MEDIUM",
        "cors_or_cookie_risk",
        "Permissive CORS wildcard or insecure cookie flag",
        re.compile(
            r"(?i)(?:Access-Control-Allow-Origin[^\n]*\*"
            r"|allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]"
            r"|(?:httponly|secure)\s*=\s*False)"
        ),
    ),
]


def mask_match(text: str) -> str:
    """Redact matched value so output reports never leak raw secrets."""
    cleaned = text.strip()
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}****{cleaned[-3:]}"


def is_ignored_line(line: str, suffix: str) -> bool:
    """Skip pure comment lines (covered by comment-security-audit) and regex rule defs."""
    s = line.strip()
    if not s:
        return True
    if suffix in {".py", ".sh", ".bash", ".yml", ".yaml", ".toml", ".env"} and s.startswith("#"):
        return True
    if suffix in {".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".c", ".cpp", ".cs"} and s.startswith("//"):
        return True
    return False


def scan_text(file_label: str, content: str, suffix: str) -> list[dict]:
    """Scan code lines for security patterns."""
    findings: list[dict] = []
    for idx, line in enumerate(content.splitlines(), start=1):
        if is_ignored_line(line, suffix):
            continue
        for severity, category, message, pattern in RULES:
            m = pattern.search(line)
            if m:
                findings.append(
                    {
                        "severity": severity,
                        "category": category,
                        "file": file_label,
                        "line": idx,
                        "message": message,
                        "snippet": mask_match(m.group(0)),
                    }
                )
    return findings


def check_tracked_env(repo: Path) -> list[dict]:
    """Flag committed .env files tracked in git."""
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "ls-files", "*.env", ".env*"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return []
    hits = []
    for rel in out.splitlines():
        name = Path(rel).name.lower()
        if name.endswith((".example", ".sample", ".template")):
            continue
        hits.append(
            {
                "severity": "CRITICAL",
                "category": "tracked_env_file",
                "file": rel,
                "line": 1,
                "message": "Environment file with potential secrets is tracked in git",
                "snippet": name,
            }
        )
    return hits


def iter_files(target: Path) -> list[Path]:
    """Collect scannable source and config files."""
    if target.is_file():
        return [target]
    files: list[Path] = []
    for p in target.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file() and (
            p.suffix.lower() in SCAN_EXTENSIONS
            or p.name.lower().startswith((".env", "docker-compose", "dockerfile"))
        ):
            files.append(p)
    return sorted(files)


def scan_git_diff(repo: Path, staged: bool) -> list[dict]:
    """Scan added lines in git diff."""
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
            suffix = Path(cur_file).suffix.lower()
            for item in scan_text(cur_file, raw[1:], suffix):
                item["line"] = cur_line
                findings.append(item)
            cur_line += 1
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Static security pre-scanner for code, crypto, and DB.")
    parser.add_argument("target", nargs="?", default=".", help="File or directory to scan.")
    parser.add_argument("--diff", action="store_true", help="Scan unstaged git diff added lines.")
    parser.add_argument("--staged", action="store_true", help="Scan staged git diff added lines.")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    findings: list[dict] = []

    if args.diff or args.staged:
        findings = scan_git_diff(target, staged=args.staged)
    else:
        if target.is_dir():
            findings.extend(check_tracked_env(target))
        for f in iter_files(target):
            # Avoid flagging scanner regex definitions themselves
            if f.name in {"scan_code_security.py", "scan_comments.py"}:
                continue
            try:
                content = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            findings.extend(scan_text(str(f), content, f.suffix.lower()))

    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(key=lambda x: (order[x["severity"]], x["file"], x["line"]))

    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        if not findings:
            print("No static security issues detected.")
        for item in findings:
            print(
                f"[{item['severity']}] {item['file']}:{item['line']} "
                f"({item['category']}) {item['message']} -> {item['snippet']}"
            )
    return 1 if any(f["severity"] in {"CRITICAL", "HIGH"} for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
