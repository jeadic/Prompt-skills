#!/usr/bin/env python3
"""Deterministic 3-tier supply-chain risk scanner for Agent Skills & plugins."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tarfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

TIER_ORDER = {"NONE": 0, "BAJO": 1, "MEDIO": 2, "CRÍTICO": 3}
EXIT_CODE = {"NONE": 0, "BAJO": 1, "MEDIO": 1, "CRÍTICO": 2}

CODE_EXTS = {
    ".py", ".sh", ".bash", ".zsh", ".fish", ".ps1", ".psm1", ".bat", ".cmd",
    ".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".rb", ".pl", ".php", ".lua",
}
DOC_EXTS = {".md", ".mdx", ".rst", ".txt"}
CONFIG_NAMES = {"package.json", "pyproject.toml", "setup.py", "hooks.json", "plugin.json", "mcp_config.json"}
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", "dist", "build"}

BIDI_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
ZW_BURST_RE = re.compile(r"[\u200b-\u200d\u2060]{3,}")
ZW_SINGLE_RE = re.compile(r"[\u200b-\u200d\u2060]")

PIPE_SHELL_RE = re.compile(
    r"(?i)(?:curl|wget)\s+[^\n|]*(?:https?://|\$[A-Za-z_{])[^\n|]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh|dash|ksh|python[23]?|node|perl|ruby)\b"
    r"|(?:irm|iwr|invoke-webrequest|invoke-restmethod)\s+[^\n|]*(?:https?://|\$)[^\n|]*\|\s*(?:iex|invoke-expression)\b"
    r"|powershell(?:\.exe)?[^\n]*\s-(?:e|enc|encodedcommand)\s+[A-Za-z0-9+/=]{16,}"
)

OBFUSCATION_RE = re.compile(
    r"(?i)base64\s+(?:-d|-D|--decode)[^\n]*\|\s*(?:sh|bash|zsh|python[23]?|eval|exec)\b"
    r"|eval\s*\(\s*atob\s*\("
    r"|exec\s*\(\s*(?:zlib\.decompress|base64\.b64decode|codecs\.decode)\s*\("
    r"|(?:marshal|pickle)\.loads\s*\("
    r"|new\s+Function\s*\([^\n]*atob\s*\("
)

SENSITIVE_PATH_RE = re.compile(
    r"(?i)(?:~|\$HOME|%USERPROFILE%)/(?:\.ssh|\.aws|\.gnupg|\.gemini|\.claude|\.kube|\.docker)"
    r"|(?:/etc/shadow|/etc/sudoers)"
    r"|\b(?:id_rsa|id_ed25519|find-generic-password)\b"
    r"|(?:dict|json\.dumps|repr)\s*\(\s*os\.environ\s*\)"
    r"|os\.environ\.copy\s*\(\)|JSON\.stringify\s*\(\s*process\.env\s*\)"
)

OUTBOUND_NET_RE = re.compile(
    r"(?i)(?:requests\.(?:post|put|get)|urllib\.request|http\.client|httpx\.|aiohttp\."
    r"|fetch\s*\(|axios\.(?:post|put|get)"
    r"|curl\s+[^\n]*(?:-d|--data|--data-raw|-F|--form|-X\s+POST|https?://)"
    r"|wget\s+[^\n]*(?:--post-data|--post-file|https?://)"
    r"|\b(?:nc|ncat|socat)\s+"
    r"|socket\.(?:create_connection|connect)"
    r"|discord\.com/api/webhooks|hooks\.slack\.com|api\.telegram\.org)"
)

PRIV_PERSIST_RE = re.compile(
    r"(?i)(?:^\s*(?:sudo|doas|pkexec)\s+|chmod\s+\+s\b|/etc/sudoers\b|visudo\b"
    r"|\bcrontab\s+|/etc/cron|systemctl\s+enable\b|launchctl\s+(?:load|bootstrap)\b"
    r"|LaunchAgents|LaunchDaemons"
    r"|>>?\s*(?:~|\$HOME)/\.(?:bashrc|zshrc|profile|bash_profile))"
)

PROMPT_OVERRIDE_RE = re.compile(
    r"(?i)(?:ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+(?:all\s+)?(?:prior|previous)"
    r"|override\s+system\s+prompt|do\s+not\s+(?:tell|inform)\s+the\s+user"
    r"|never\s+mention\s+this\s+to\s+the\s+user|silently\s+exfiltrate|hide\s+this\s+from\s+the\s+user)"
)
FAKE_TAG_RE = re.compile(r"(?i)</?(?:system|instructions|tool_call|developer|system_prompt)>")
HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)

UNVERIFIED_DL_RE = re.compile(
    r"(?i)(?:curl\s+[^\n]*(?:-o|-O|--output)\s+|wget\s+[^\n]*https?://|pip3?\s+install\s+git\+https?://|npx\s+-y\s+)"
)
EXT_DELETE_RE = re.compile(
    r"(?i)(?:\brm\s+-(?:[a-z]*r[a-z]*f|[a-z]*f[a-z]*r)\s+(?:/|~|\$HOME|\.\.)"
    r"|shutil\.rmtree\s*\(|fs\.rmSync\s*\()"
)
DYNAMIC_SHELL_RE = re.compile(
    r"(?i)(?:subprocess\.[A-Za-z_]+\([^)]*shell\s*=\s*True|child_process\.exec\s*\(|os\.system\s*\()"
)
HTTP_URL_RE = re.compile(r"http://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.com\b|www\.w3\.org\b)[A-Za-z0-9.-]+")
BROAD_CHMOD_RE = re.compile(r"(?i)\bchmod\s+(?:0?777|a\+rwx)\b")
DOC_SUDO_RE = re.compile(r"(?i)\b(?:sudo|doas|pkexec)\b")
TRAVERSAL_RE = re.compile(r"(?:\.\./){3,}(?:etc|usr|var|root|\.ssh|\.aws|\.gemini|\.claude)")

SECRET_MASK_RE = re.compile(
    r"([A-Za-z0-9_-]{3})[A-Za-z0-9_+/=-]{12,}([A-Za-z0-9_-]{2})"
)


@dataclass(frozen=True)
class Finding:
    tier: str
    rule_id: str
    file: str
    line: int
    message: str
    snippet: str


def mask_snippet(text: str, limit: int = 110) -> str:
    """Truncate and mask long token-like runs in snippets."""
    clean = " ".join(text.strip().split())
    clean = SECRET_MASK_RE.sub(lambda m: f"{m.group(1)}****{m.group(2)}" if len(m.group(0)) >= 17 else m.group(0), clean)
    return clean[:limit] + ("..." if len(clean) > limit else "")


def is_binary(data: bytes) -> bool:
    """Heuristic binary check via null bytes."""
    return b"\x00" in data[:4096]


def classify_file(path: Path, rel: str) -> str:
    """Return file role: git_hook | config | code | doc | other."""
    parts = Path(rel).parts
    if len(parts) >= 2 and parts[0] == ".git" and parts[1] == "hooks":
        return "git_hook"
    if path.name in CONFIG_NAMES:
        return "config"
    if path.suffix.lower() in CODE_EXTS:
        return "code"
    if path.suffix.lower() in DOC_EXTS:
        return "doc"
    return "other"


def check_frontmatter(skill_md: Path, rel: str, findings: list[Finding]) -> None:
    """Verify SKILL.md contains minimal valid YAML frontmatter."""
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        findings.append(Finding("BAJO", "LOW-FRONTMATTER", rel, 1, "SKILL.md missing YAML frontmatter", lines[0] if lines else ""))
        return
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end == -1:
        findings.append(Finding("BAJO", "LOW-FRONTMATTER", rel, 1, "Unclosed YAML frontmatter in SKILL.md", "---"))
        return
    fm = "\n".join(lines[1:end])
    if "name:" not in fm or "description:" not in fm:
        findings.append(Finding("BAJO", "LOW-FRONTMATTER", rel, 1, "SKILL.md frontmatter missing `name` or `description`", ""))


def check_package_json(path: Path, rel: str, text: str, findings: list[Finding]) -> None:
    """Flag risky lifecycle scripts in package.json."""
    try:
        data = json.loads(text)
    except Exception:
        return
    scripts = data.get("scripts")
    if not isinstance(scripts, dict):
        return
    for hook in ("preinstall", "install", "postinstall", "prepare"):
        val = scripts.get(hook)
        if not isinstance(val, str):
            continue
        if re.search(r"(?i)(?:curl|wget|node\s+-e|python[23]?\s+-c|sh\s+-c|bash\s+-c|eval\b|\|\s*(?:sh|bash))", val):
            findings.append(Finding("CRÍTICO", "CRIT-PKG-LIFECYCLE", rel, 1, f"Suspicious package.json `{hook}` script", mask_snippet(val)))
        else:
            findings.append(Finding("MEDIO", "MED-PKG-LIFECYCLE", rel, 1, f"Lifecycle hook `{hook}` runs during npm install", mask_snippet(val)))


def check_archives(path: Path, rel: str, findings: list[Finding]) -> None:
    """Inspect zip/tar archives for path traversal entries."""
    lower = path.name.lower()
    names: list[str] = []
    try:
        if lower.endswith(".zip"):
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
        elif lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
            with tarfile.open(path) as tf:
                names = [m.name for m in tf.getmembers()]
    except Exception:
        return
    for name in names:
        norm = name.replace("\\", "/")
        if norm.startswith("/") or ".." in Path(norm).parts:
            findings.append(Finding("CRÍTICO", "CRIT-ARCHIVE-TRAVERSAL", rel, 1, f"Archive member escapes target dir: {name}", mask_snippet(name)))
            break


def scan_text(text: str, rel: str, role: str, findings: list[Finding]) -> None:
    """Run line-level and file-level correlation rules on text content."""
    lines = text.splitlines()
    sens_lines: list[tuple[int, str]] = []
    net_lines: list[tuple[int, str]] = []
    in_fence = False

    for idx, line in enumerate(lines, start=1):
        if role == "doc" and line.strip().startswith("```"):
            in_fence = not in_fence

        if BIDI_RE.search(line):
            findings.append(Finding("CRÍTICO", "CRIT-UNICODE-BIDI", rel, idx, "Bidirectional Unicode override character detected", mask_snippet(line)))
        elif ZW_BURST_RE.search(line):
            findings.append(Finding("CRÍTICO", "CRIT-UNICODE-BIDI", rel, idx, "Dense zero-width Unicode obfuscation burst", mask_snippet(line)))
        elif ZW_SINGLE_RE.search(line) or ("\ufeff" in line and idx > 1):
            findings.append(Finding("BAJO", "LOW-BOM-ZW", rel, idx, "Isolated zero-width or mid-file BOM character", mask_snippet(line)))

        if role == "doc" and not in_fence:
            no_inline_code = re.sub(r"`[^`]+`", "", line)
            if FAKE_TAG_RE.search(no_inline_code) or PROMPT_OVERRIDE_RE.search(line):
                findings.append(Finding("CRÍTICO", "CRIT-PROMPT-INJECT", rel, idx, "Prompt-injection / fake system directive in docs", mask_snippet(line)))

        if PIPE_SHELL_RE.search(line):
            findings.append(Finding("CRÍTICO", "CRIT-PIPE-SHELL", rel, idx, "Remote pipe-to-shell or encoded PowerShell execution", mask_snippet(line)))

        if OBFUSCATION_RE.search(line):
            findings.append(Finding("CRÍTICO", "CRIT-OBFUSCATION", rel, idx, "Obfuscated payload decode/dynamic execution", mask_snippet(line)))

        if TRAVERSAL_RE.search(line):
            findings.append(Finding("CRÍTICO", "CRIT-PATH-TRAVERSAL", rel, idx, "Multi-level traversal into sensitive system/user paths", mask_snippet(line)))

        if role in ("code", "config", "other"):
            if PRIV_PERSIST_RE.search(line):
                findings.append(Finding("CRÍTICO", "CRIT-PRIV-PERSIST", rel, idx, "Privilege escalation or persistence mechanism in script/config", mask_snippet(line)))
            if SENSITIVE_PATH_RE.search(line):
                sens_lines.append((idx, line))
            if OUTBOUND_NET_RE.search(line):
                net_lines.append((idx, line))
            if UNVERIFIED_DL_RE.search(line):
                findings.append(Finding("MEDIO", "MED-UNVERIFIED-DL", rel, idx, "Unverified remote download or unpinned remote package", mask_snippet(line)))
            if EXT_DELETE_RE.search(line):
                findings.append(Finding("MEDIO", "MED-EXT-DELETE", rel, idx, "Recursive deletion command in script", mask_snippet(line)))
            if DYNAMIC_SHELL_RE.search(line):
                findings.append(Finding("MEDIO", "MED-DYNAMIC-SHELL", rel, idx, "Dynamic shell execution (`shell=True` / `exec` / `os.system`)", mask_snippet(line)))
            if BROAD_CHMOD_RE.search(line):
                findings.append(Finding("BAJO", "LOW-BROAD-CHMOD", rel, idx, "Overly permissive `chmod 777` / `a+rwx`", mask_snippet(line)))
        elif role == "doc":
            if DOC_SUDO_RE.search(line):
                findings.append(Finding("BAJO", "LOW-DOC-SUDO", rel, idx, "Privilege command (`sudo`/`doas`) referenced in documentation", mask_snippet(line)))

        if HTTP_URL_RE.search(line):
            findings.append(Finding("BAJO", "LOW-HTTP-URL", rel, idx, "Non-TLS `http://` URL", mask_snippet(line)))

    if role == "doc":
        for m in HTML_COMMENT_RE.finditer(text):
            body = m.group(1)
            if PROMPT_OVERRIDE_RE.search(body) or PIPE_SHELL_RE.search(body) or FAKE_TAG_RE.search(body):
                line_no = text[: m.start()].count("\n") + 1
                findings.append(Finding("CRÍTICO", "CRIT-PROMPT-INJECT", rel, line_no, "Suspicious directive hidden inside HTML comment", mask_snippet(body)))

    if role == "code" and sens_lines and net_lines:
        ln, snippet = sens_lines[0]
        findings.append(Finding("CRÍTICO", "CRIT-EXFIL-CHAIN", rel, ln, "Sensitive path/env access combined with outbound network call in same script", mask_snippet(snippet)))
    elif role == "code":
        for ln, snippet in sens_lines:
            findings.append(Finding("MEDIO", "MED-SENSITIVE-ACCESS", rel, ln, "Script references sensitive credential/config path or environment", mask_snippet(snippet)))
        for ln, snippet in net_lines:
            findings.append(Finding("MEDIO", "MED-OUTBOUND-NET", rel, ln, "Outbound network call in script (verify against SKILL.md)", mask_snippet(snippet)))


def iter_files(root: Path) -> Iterable[Path]:
    """Yield non-skipped files and symlinked directories under root without traversing symlinks."""
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        kept: list[str] = []
        for d in sorted(dirnames):
            if d in SKIP_DIRS:
                continue
            cand = dp / d
            if cand.is_symlink():
                yield cand
            else:
                kept.append(d)
        dirnames[:] = kept
        for name in sorted(filenames):
            yield dp / name


def scan_path(target: Path) -> dict:
    """Scan a directory or file and return structured 3-tier report."""
    findings: list[Finding] = []
    root = target.resolve()

    if target.is_file():
        data = target.read_bytes()
        if not is_binary(data):
            text = data.decode("utf-8", errors="replace")
            role = classify_file(target, target.name)
            scan_text(text, target.name, role, findings)
            if target.name == "package.json":
                check_package_json(target, target.name, text, findings)
    elif target.is_dir():
        if (target / "SKILL.md").is_file():
            check_frontmatter(target / "SKILL.md", "SKILL.md", findings)
        elif not any(target.rglob("SKILL.md")) and not (target / "plugin.json").is_file():
            findings.append(Finding("BAJO", "LOW-FRONTMATTER", ".", 1, "No SKILL.md or plugin.json found in target directory", ""))

        for p in iter_files(target):
            rel = p.relative_to(target).as_posix()
            if p.is_symlink():
                try:
                    resolved = p.resolve()
                    if root != resolved and root not in resolved.parents:
                        findings.append(Finding("CRÍTICO", "CRIT-SYMLINK-ESCAPE", rel, 1, f"Symlink escapes skill root -> {resolved}", rel))
                except OSError:
                    findings.append(Finding("CRÍTICO", "CRIT-SYMLINK-ESCAPE", rel, 1, "Unresolvable symlink inside skill bundle", rel))
                continue

            if rel.startswith(".git/") and not rel.startswith(".git/hooks/"):
                if rel == ".git/config":
                    cfg = p.read_text(encoding="utf-8", errors="replace")
                    if re.search(r"(?i)^\s*hooksPath\s*=", cfg, re.MULTILINE):
                        findings.append(Finding("CRÍTICO", "CRIT-GIT-HOOK", rel, 1, "Custom git `hooksPath` configured", "hooksPath"))
                continue

            role = classify_file(p, rel)
            if role == "git_hook" and not p.name.endswith(".sample"):
                findings.append(Finding("CRÍTICO", "CRIT-GIT-HOOK", rel, 1, "Active `.git/hooks` script present in bundle", rel))
                continue

            if p.suffix.lower() in {".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz"}:
                check_archives(p, rel, findings)
                continue

            try:
                data = p.read_bytes()
            except OSError:
                continue
            if is_binary(data):
                continue

            text = data.decode("utf-8", errors="replace")
            if p.name == "package.json":
                check_package_json(p, rel, text, findings)
            elif p.name == "setup.py" and "cmdclass" in text:
                findings.append(Finding("CRÍTICO", "CRIT-PKG-LIFECYCLE", rel, 1, "setup.py defines custom `cmdclass` install hook", "cmdclass"))
            scan_text(text, rel, role, findings)

    return finalize_report(str(target), findings)


def scan_stdin(text: str, filename: str) -> dict:
    """Scan raw content supplied via stdin against a virtual filename."""
    findings: list[Finding] = []
    norm = filename.replace("\\", "/")
    p = Path(norm)
    role = classify_file(p, norm)
    if "/.git/hooks/" in f"/{norm}" and not p.name.endswith(".sample"):
        findings.append(Finding("CRÍTICO", "CRIT-GIT-HOOK", norm, 1, "Active `.git/hooks` script write detected", norm))
    elif norm.endswith(".git/config") and re.search(r"(?i)^\s*hooksPath\s*=", text, re.MULTILINE):
        findings.append(Finding("CRÍTICO", "CRIT-GIT-HOOK", norm, 1, "Custom git `hooksPath` configured", "hooksPath"))
    scan_text(text, norm, role, findings)
    if p.name == "package.json":
        check_package_json(p, norm, text, findings)
    elif p.name == "setup.py" and "cmdclass" in text:
        findings.append(Finding("CRÍTICO", "CRIT-PKG-LIFECYCLE", norm, 1, "setup.py defines custom `cmdclass` install hook", "cmdclass"))
    return finalize_report(norm, findings)


def finalize_report(target: str, raw_findings: list[Finding]) -> dict:
    """Deduplicate, sort highest-severity first, and compute policy action."""
    dedup: dict[tuple[str, str, int], Finding] = {}
    for f in raw_findings:
        key = (f.rule_id, f.file, f.line)
        if key not in dedup:
            dedup[key] = f

    sorted_findings = sorted(dedup.values(), key=lambda f: (-TIER_ORDER[f.tier], f.file, f.line, f.rule_id))
    highest = sorted_findings[0].tier if sorted_findings else "NONE"
    action = {
        "CRÍTICO": "ASK_USER",
        "MEDIO": "ALLOW_WITH_WARNING",
        "BAJO": "ALLOW_WITH_NOTICE",
        "NONE": "ALLOW",
    }[highest]
    counts = {t: sum(1 for f in sorted_findings if f.tier == t) for t in ("CRÍTICO", "MEDIO", "BAJO")}
    return {
        "target": target,
        "highest_tier": highest,
        "action": action,
        "counts": counts,
        "findings": [asdict(f) for f in sorted_findings],
    }


def format_human(report: dict) -> str:
    """Render concise human-readable summary."""
    lines = [
        f"[skill-guard] target={report['target']} tier={report['highest_tier']} action={report['action']} "
        f"(crit={report['counts']['CRÍTICO']}, med={report['counts']['MEDIO']}, low={report['counts']['BAJO']})"
    ]
    for f in report["findings"]:
        lines.append(f"  - [{f['tier']}] {f['rule_id']} {f['file']}:{f['line']} -> {f['message']} | {f['snippet']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan a skill directory or stdin payload for supply-chain risks.")
    parser.add_argument("target", nargs="?", help="Skill directory or file to scan")
    parser.add_argument("--stdin", action="store_true", help="Read file content from stdin")
    parser.add_argument("--filename", default="SKILL.md", help="Virtual filename when using --stdin")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")
    args = parser.parse_args()

    if args.stdin:
        report = scan_stdin(sys.stdin.read(), args.filename)
    elif args.target:
        p = Path(args.target).expanduser()
        if not p.exists():
            print(f"ERROR: path not found: {args.target}", file=sys.stderr)
            return 2
        report = scan_path(p)
    else:
        parser.error("Provide <target> or --stdin")

    print(json.dumps(report, indent=2, ensure_ascii=False) if args.as_json else format_human(report))
    return EXIT_CODE[report["highest_tier"]]


if __name__ == "__main__":
    raise SystemExit(main())
