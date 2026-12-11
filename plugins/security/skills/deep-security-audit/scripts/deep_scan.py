#!/usr/bin/env python3
"""Deterministic deep security pre-scanner (code, browser leaks, exposed files, Git history, manifests)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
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
    ".nuxt",
    "target",
    "vendor",
}

SCAN_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".html",
    ".go", ".rs", ".java", ".kt", ".cs", ".php", ".rb", ".sql",
    ".yml", ".yaml", ".toml", ".ini", ".conf", ".json", ".env",
    ".sh", ".bash", ".ps1",
}

PUBLIC_STATIC_DIRS = {"public", "static", "www", "webroot", "htdocs", "dist", "build", "assets"}

EXPOSED_FILE_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("CRITICAL", "env_or_private_key", re.compile(r"(?i)^(?:\.env(?:\.(?!example$|sample$|template$).+)?|id_(?:rsa|dsa|ecdsa|ed25519)|.*\.(?:pem|key|p12|pfx))$")),
    ("HIGH", "db_or_dump_file", re.compile(r"(?i)^.*\.(?:sqlite|sqlite3|db|sql|dump|bak|old|orig)$")),
    ("MEDIUM", "sourcemap_in_public", re.compile(r"(?i)^.*\.(?:js|css)\.map$")),
)

SECRET_RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    (
        "CRITICAL",
        "hardcoded_secret",
        "Potential hardcoded secret, token, private key, or credential URI",
        re.compile(
            r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----"
            r"|gh[pousr]_[A-Za-z0-9]{20,}"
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
            r"(?i)(?:\b(?:db_pass(?:word)?|password|passwd|secret_key|jwt_secret|api_secret|master_key|encryption_key|private_key)\b\s*[:=]\s*['\"][^'\"$\{\}]{4,}['\"]"
            r"|getenv\([^,]+,\s*['\"][^'\"]{3,}['\"]\s*\))"
        ),
    ),
]

UNQUOTED_ENV_SECRET_RE = re.compile(
    r"(?i)^\s*(?:export\s+)?(?:[A-Z0-9_]*(?:PASSWORD|PASSWD|SECRET|TOKEN|PRIVATE_KEY|API_KEY|AUTH_KEY|JWT_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|DATABASE_URL|REDIS_URL))[A-Z0-9_]*\s*=\s*(?!\s*$)(?!['\"]?(?:changeme|example|placeholder|your[-_]|replace[-_]|dummy|test|true|false|null|none|<[^>]+>|\$\{[^}]+\})['\"]?\s*(?:#|$))[^\s#]{4,}"
)

CODE_RULES: list[tuple[str, str, str, re.Pattern[str]]] = [
    *SECRET_RULES,
    (
        "CRITICAL",
        "browser_exposed_secret",
        "Potential API secret/key exposed via client-side env prefix or frontend config",
        re.compile(
            r"(?i)\b(?:VITE|NEXT_PUBLIC|REACT_APP|NUXT_PUBLIC|PUBLIC)_[A-Z0-9_]*(?:SECRET|TOKEN|PRIVATE|PASSWORD|API_KEY|SERVICE_ROLE)[A-Z0-9_]*\b"
        ),
    ),
    (
        "HIGH",
        "weak_crypto_or_prng",
        "Weak hashing/cipher primitive or non-CSPRNG randomness",
        re.compile(
            r"(?i)(?:hashlib\.(?:md5|sha1)\s*\("
            r"|createHash\(\s*['\"](?:md5|sha1)['\"]\s*\)"
            r"|MODE_" r"ECB|AES/" r"ECB"
            r"|Math\.random\(\))"
        ),
    ),
    (
        "HIGH",
        "sql_injection_risk",
        "Potential dynamic SQL interpolation (require parameterized queries)",
        re.compile(
            r"(?i)(?:\b(?:execute|executemany|query|raw)\s*\(\s*(?:f['\"]|['\"][^'\"]*(?:SELECT|INSERT|UPDATE|DELETE)[^'\"]*['\"]\s*[+%])"
            r"|(?:SELECT|INSERT|UPDATE|DELETE)\b[^\n;]*\$\{[^}]+\})"
        ),
    ),
    (
        "HIGH",
        "xss_sink",
        "Potential unescaped HTML/XSS sink (verify strict sanitization or CSP)",
        re.compile(
            r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=|\.outerHTML\s*=|document\.write\(|v-html\s*=|\{@html\b)"
        ),
    ),
    (
        "HIGH",
        "csrf_disabled",
        "CSRF protection explicitly disabled",
        re.compile(r"(?i)(?:@csrf_exempt\b|WTF_CSRF_ENABLED\s*=\s*False|csrf\s*:\s*false)"),
    ),
    (
        "HIGH",
        "debug_enabled",
        "Debug mode enabled (must be disabled in production)",
        re.compile(r"(?i)(?:\bDEBUG\s*=\s*(?:True|true|1)\b|app\.run\([^)]*debug\s*=\s*True|NODE_ENV\s*=\s*development)"),
    ),
    (
        "HIGH",
        "tls_disabled",
        "TLS/SSL verification disabled",
        re.compile(
            r"(?i)(?:verify\s*=\s*False"
            r"|rejectUnauthorized\s*:\s*false"
            r"|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0"
            r"|InsecureSkipVerify\s*:\s*true"
            r"|sslmode\s*=\s*disable)"
        ),
    ),
    (
        "HIGH",
        "unsafe_exec_or_deser",
        "Unsafe shell execution or deserialization",
        re.compile(
            r"(?i)(?:shell\s*=\s*True|pickle\.loads?\(|yaml\.load\((?![^)]*Loader\s*=\s*(?:yaml\.)?SafeLoader)|child_process\.exec\()"
        ),
    ),
    (
        "MEDIUM",
        "cors_wildcard",
        "Wildcard CORS origin (never pair with credentials; restrict to explicit origins)",
        re.compile(r"(?i)(?:Access-Control-" r"Allow-Origin[^\n]*\*|allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]|origin\s*:\s*(?:\*|true))"),
    ),
    (
        "MEDIUM",
        "insecure_cookie",
        "Insecure cookie attribute (require HttpOnly, Secure, SameSite)",
        re.compile(r"(?i)(?:httponly\s*[:=]\s*(?:False|false)|secure\s*[:=]\s*(?:False|false)|samesite\s*[:=]\s*['\"]?none['\"]?)"),
    ),
    (
        "MEDIUM",
        "exposed_db_port",
        "Database port bound broadly or trust/empty-password DB auth",
        re.compile(
            r"(?i)(?:['\"]?(?:5432|3306|27017|6379):(?:5432|3306|27017|6379)['\"]?"
            r"|POSTGRES_HOST_AUTH_METHOD\s*[:=]\s*['\"]?trust"
            r"|ALLOW_EMPTY_PASSWORD\s*[:=]\s*['\"]?yes)"
        ),
    ),
]


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def mask_value(text: str) -> str:
    """Mask long literal values to avoid printing raw secrets."""
    s = text.strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}****{s[-2:]}"


def iter_files(target: Path):
    if target.is_file():
        yield target
        return
    for p in sorted(target.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        name_l = p.name.lower()
        if p.suffix.lower() in SCAN_EXTENSIONS or name_l.startswith(("dockerfile", ".env", "nginx", "caddy")):
            yield p


def scan_code_and_configs(target: Path) -> list[dict]:
    findings: list[dict] = []
    for path in iter_files(target):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        is_env_file = path.name.lower().startswith(".env") and not any(
            path.name.lower().endswith(s) for s in (".example", ".sample", ".template")
        )
        for lineno, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            matched_rule = False
            for severity, rule_id, message, pattern in CODE_RULES:
                m = pattern.search(line)
                if not m:
                    continue
                matched_rule = True
                if rule_id == "debug_enabled" and (
                    path.name.lower() == "package.json"
                    or any(k in path.name.lower() for k in ("test", "dev", "local", "example"))
                ):
                    severity = "LOW"
                findings.append({
                    "severity": severity,
                    "rule": rule_id,
                    "file": str(path),
                    "line": lineno,
                    "message": message,
                    "snippet": mask_value(m.group(0)),
                })
            if is_env_file and not matched_rule:
                m_env = UNQUOTED_ENV_SECRET_RE.search(line.lstrip("\ufeff"))
                if m_env:
                    findings.append({
                        "severity": "CRITICAL",
                        "rule": "env_plaintext_secret",
                        "file": str(path),
                        "line": lineno,
                        "message": "Plaintext secret in .env file",
                        "snippet": mask_value(m_env.group(0)),
                    })
    return findings


def scan_exposed_files(target: Path) -> list[dict]:
    findings: list[dict] = []
    if target.is_file():
        return findings

    tracked_set: set[str] = set()
    if (target / ".git").exists():
        try:
            proc = subprocess.run(
                ["git", "-C", str(target), "ls-files"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if proc.returncode == 0:
                tracked_set = {l.strip().replace("\\", "/") for l in proc.stdout.splitlines() if l.strip()}
        except (OSError, subprocess.SubprocessError):
            pass

    non_public_skip = SKIP_DIRS - PUBLIC_STATIC_DIRS
    for p in sorted(target.rglob("*")):
        if not p.is_file():
            continue
        if any(part in non_public_skip for part in p.parts):
            continue
        rel = p.relative_to(target).as_posix()
        in_public = any(part.lower() in PUBLIC_STATIC_DIRS for part in p.parts)
        for sev, rule_id, pat in EXPOSED_FILE_PATTERNS:
            if not pat.match(p.name):
                continue
            if rule_id == "sourcemap_in_public" and not in_public:
                continue
            is_tracked = rel in tracked_set
            effective_sev = "CRITICAL" if (rule_id == "env_or_private_key" and (is_tracked or in_public)) else sev
            findings.append({
                "severity": effective_sev,
                "rule": rule_id,
                "file": str(p),
                "line": 1,
                "message": f"Sensitive/exposed file ({'tracked in Git' if is_tracked else ('in public dir' if in_public else 'present on disk')})",
                "snippet": p.name,
            })
    return findings


def scan_git_history(target: Path, max_commits: int) -> list[dict]:
    findings: list[dict] = []
    if not (target / ".git").exists():
        return findings
    cmd = ["git", "-C", str(target), "log", "--all", f"-n{max_commits}", "-p", "--unified=0", "--no-color"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return findings

    cur_commit = ""
    cur_file = ""
    cur_line = 0
    for raw in proc.stdout.splitlines():
        if raw.startswith("commit "):
            cur_commit = raw.split()[1][:10]
        elif raw.startswith("+++ b/"):
            cur_file = raw[6:]
        elif raw.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw)
            cur_line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and not raw.startswith("+++"):
            added = raw[1:]
            matched = False
            for sev, rule_id, msg, pat in SECRET_RULES:
                m = pat.search(added)
                if m:
                    matched = True
                    findings.append({
                        "severity": sev,
                        "rule": f"git_history_{rule_id}",
                        "file": f"{cur_commit}:{cur_file}",
                        "line": cur_line,
                        "message": f"{msg} (in Git history; rotate/revoke before rewriting)",
                        "snippet": mask_value(m.group(0)),
                    })
            if not matched:
                base_l = Path(cur_file).name.lower()
                is_env_diff = base_l.startswith(".env") and not any(
                    base_l.endswith(s) for s in (".example", ".sample", ".template")
                )
                if is_env_diff:
                    m_env = UNQUOTED_ENV_SECRET_RE.search(added.lstrip("\ufeff"))
                    if m_env:
                        findings.append({
                            "severity": "CRITICAL",
                            "rule": "git_history_env_secret",
                            "file": f"{cur_commit}:{cur_file}",
                            "line": cur_line,
                            "message": "Plaintext .env secret in Git history; rotate/revoke before rewriting",
                            "snippet": mask_value(m_env.group(0)),
                        })
            cur_line += 1
    return findings


def detect_ecosystems(target: Path) -> list[dict[str, object]]:
    """Identify dependency manifests up to depth 3 and recommend audit commands."""
    ecosystems: list[dict[str, object]] = []
    if target.is_file():
        return ecosystems

    manifest_dirs: list[Path] = [target]
    for sub in sorted(target.rglob("*")):
        if not sub.is_dir() or any(part in SKIP_DIRS for part in sub.parts):
            continue
        try:
            depth = len(sub.relative_to(target).parts)
        except ValueError:
            continue
        if 1 <= depth <= 3:
            manifest_dirs.append(sub)

    for mdir in manifest_dirs:
        rel_dir = "." if mdir == target else mdir.relative_to(target).as_posix()
        prefix = "" if rel_dir == "." else f"{rel_dir}/"
        if (mdir / "package.json").is_file():
            cmds = ["npm audit --omit=dev", "npx depcheck"]
            if (mdir / "pnpm-lock.yaml").is_file():
                cmds = ["pnpm audit --prod", "pnpm dlx knip"]
            elif (mdir / "yarn.lock").is_file():
                cmds = ["yarn audit --groups dependencies", "npx depcheck"]
            ecosystems.append({"ecosystem": "node", "manifest": f"{prefix}package.json", "commands": cmds})
        if any((mdir / f).is_file() for f in ("pyproject.toml", "requirements.txt", "requirements-prod.txt")):
            ecosystems.append({
                "ecosystem": "python",
                "manifest": f"{prefix}pyproject.toml|requirements.txt",
                "commands": ["pip-audit", "vulture ."],
            })
        if (mdir / "go.mod").is_file():
            ecosystems.append({"ecosystem": "go", "manifest": f"{prefix}go.mod", "commands": ["govulncheck ./...", "go mod tidy -diff"]})
        if (mdir / "Cargo.toml").is_file():
            ecosystems.append({"ecosystem": "rust", "manifest": f"{prefix}Cargo.toml", "commands": ["cargo audit", "cargo machete"]})
        if (mdir / "composer.json").is_file():
            ecosystems.append({"ecosystem": "php", "manifest": f"{prefix}composer.json", "commands": ["composer audit"]})
    return ecosystems


def main() -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Deep security pre-scanner.")
    parser.add_argument("target", nargs="?", default=".")
    parser.add_argument("--git-history", action="store_true", help="Scan recent Git history commits for leaked secrets.")
    parser.add_argument("--max-commits", type=int, default=200)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.exists():
        print(f"ERROR: target not found: {target}", file=sys.stderr)
        return 2

    findings = scan_code_and_configs(target) + scan_exposed_files(target)
    if args.git_history:
        findings.extend(scan_git_history(target, args.max_commits))

    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    findings.sort(key=lambda f: (order.get(f["severity"], 9), f["file"], f["line"]))
    ecosystems = detect_ecosystems(target)

    if args.json:
        print(json.dumps({"findings": findings, "ecosystems": ecosystems}, indent=2))
    else:
        if not findings:
            print("No static/file/history issues flagged by deep_scan.py.")
        for item in findings:
            print(f"[{item['severity']}] {item['file']}:{item['line']} ({item['rule']}) {item['message']} -> {item['snippet']}")
        if ecosystems:
            print("\nDetected dependency ecosystems (run read-only audits):")
            for eco in ecosystems:
                print(f"  - {eco['ecosystem']} ({eco['manifest']}): {', '.join(eco['commands'])}")

    return 1 if any(f["severity"] in ("CRITICAL", "HIGH") for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())

