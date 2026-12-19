#!/usr/bin/env python3
"""Cloud-only Antigravity chat session sync via Google Drive CLI (0 LLM tokens)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DRIVE_ROOT_FOLDER = "Antigravity-Chats"
SYNC_STATE_REL = ".agents/chat-sync.json"
LOCAL_CFG_PATH = Path.home() / ".gemini" / "config" / "chat-sync.json"
_ACTIVE_QUOTA_PROJECT: str | None = None

TEXT_SCAN_EXTS = {".jsonl", ".md", ".txt", ".pbtxt", ".json", ".log"}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("gitlab_token", re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}\b")),
    ("api_key", re.compile(r"\b(?:sk-(?:live|test|proj)?-?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,})\b")),
    ("bearer_jwt", re.compile(r"(?:\bBearer\s+[A-Za-z0-9._-]{16,}|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]+)?)")),
    ("auth_url", re.compile(r"(?i)(?:https?|ftp|ssh|postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s/'\":]+:[^\s/@'\"]+@[^\s'\"]+")),
    ("credential_assign", re.compile(r"(?i)(\b(?:password|passwd|contrase[nñ]a|secret_key|jwt_secret|api_secret|master_key|private_key)\b['\"]?\s*[:=]\s*['\"]?)([^\s'\"`,}]{4,})")),
)


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ag_home() -> Path:
    override = os.environ.get("CHAT_SYNC_AG_HOME", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".gemini" / "antigravity").resolve()


def _safe_slug(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-.")
    return cleaned or "default-project"


def _resolve_project_slug(root: Path, explicit: str | None) -> str:
    if explicit:
        return _safe_slug(explicit)
    return _safe_slug(root.resolve().name)


def _resolve_conv_id(explicit: str | None) -> str | None:
    cid = (explicit or os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")).strip()
    if not cid:
        return None
    if not re.fullmatch(r"[A-Za-z0-9._-]+", cid):
        raise ValueError(f"Invalid conversation ID: {cid!r}")
    return cid


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _mask_secret(raw: str) -> str:
    s = raw.strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}****{s[-2:]}"


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".chatsync-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def resolve_git_exclude(root: Path) -> Path | None:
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


def detect_git_mode(root: Path) -> str:
    res = root.resolve()
    gi = res / ".gitignore"
    if gi.is_file() and SYNC_STATE_REL in {l.strip().lstrip("/") for l in gi.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()}:
        return "gitignore"
    excl = resolve_git_exclude(res)
    if excl and excl.is_file() and SYNC_STATE_REL in {l.strip().lstrip("/") for l in excl.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()}:
        return "exclude"
    try:
        inside = subprocess.run(
            ["git", "-C", str(res), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip().lower() != "true":
            return "non-git"
        chk = subprocess.run(
            ["git", "-C", str(res), "check-ignore", "-q", SYNC_STATE_REL],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return "ignored" if chk.returncode == 0 else "tracked"
    except OSError:
        return "non-git"


def load_sync_state(root: Path) -> dict:
    sp = root.resolve() / SYNC_STATE_REL
    if not sp.is_file():
        return {"schema_version": 1, "project": _resolve_project_slug(root, None), "sessions": {}}
    data = json.loads(sp.read_text(encoding="utf-8-sig", errors="replace"))
    if not isinstance(data, dict):
        return {"schema_version": 1, "project": _resolve_project_slug(root, None), "sessions": {}}
    data.setdefault("schema_version", 1)
    data.setdefault("sessions", {})
    return data


def save_sync_state(root: Path, data: dict) -> Path:
    sp = root.resolve() / SYNC_STATE_REL
    data["updated_at"] = _now_iso()
    _atomic_write(sp, json.dumps(data, indent=2) + "\n")
    return sp


def _find_gdrive_bin() -> str | None:
    return shutil.which("gdrive")


def _resolve_quota_project(explicit: str | None) -> str | None:
    if explicit and explicit.strip():
        return explicit.strip()
    env_val = os.environ.get("CHAT_SYNC_QUOTA_PROJECT", "").strip()
    if env_val:
        return env_val
    if LOCAL_CFG_PATH.is_file():
        try:
            cfg = json.loads(LOCAL_CFG_PATH.read_text(encoding="utf-8-sig", errors="replace"))
            val = str(cfg.get("quota_project_id") or "").strip()
            if val:
                return val
        except Exception:
            pass
    return None


def _run_gdrive(args: list[str], expect_json: bool = True) -> tuple[int, object, str]:
    exe = _find_gdrive_bin()
    if not exe:
        return 127, None, "gdrive CLI not found in PATH (ensure Google Drive plugin is installed and signed in)."
    cmd = [exe, *args]
    if _ACTIVE_QUOTA_PROJECT and "--quota_project_id" not in cmd:
        cmd.extend(["--quota_project_id", _ACTIVE_QUOTA_PROJECT])
    if expect_json and "--json" not in cmd:
        cmd.append("--json")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if proc.returncode != 0:
        return proc.returncode, None, (proc.stderr or proc.stdout).strip()
    out = proc.stdout.strip()
    if not expect_json:
        return 0, out, ""
    if not out:
        return 0, [], ""
    try:
        return 0, json.loads(out), ""
    except json.JSONDecodeError:
        return 0, out, ""


def _ensure_drive_folder(name: str, parent_id: str | None = None) -> tuple[str | None, str | None]:
    search_args = ["readonly", "search", "--name-exact", name, "--type", "folder"]
    if parent_id:
        search_args.extend(["--parent-id", parent_id])
    rc, items, err = _run_gdrive(search_args, expect_json=True)
    if rc != 0:
        return None, err
    if isinstance(items, list) and items:
        return str(items[0]["id"]), None

    mk_args = ["mutate", "mkdir", name]
    if parent_id:
        mk_args.extend(["--parent", parent_id])
    rc, created, err = _run_gdrive(mk_args, expect_json=True)
    if rc != 0:
        return None, err
    if isinstance(created, dict) and created.get("id"):
        return str(created["id"]), None
    rc2, items2, err2 = _run_gdrive(search_args, expect_json=True)
    if rc2 == 0 and isinstance(items2, list) and items2:
        return str(items2[0]["id"]), None
    return None, err2 or "Unable to resolve created Drive folder ID."


def _find_drive_folder(name: str, parent_id: str | None = None) -> tuple[str | None, str | None]:
    args = ["readonly", "search", "--name-exact", name, "--type", "folder"]
    if parent_id:
        args.extend(["--parent-id", parent_id])
    rc, items, err = _run_gdrive(args, expect_json=True)
    if rc != 0:
        return None, err
    if isinstance(items, list) and items:
        return str(items[0]["id"]), None
    return None, None


def _list_drive_children(folder_id: str) -> tuple[list[dict], str | None]:
    rc, items, err = _run_gdrive(["readonly", "ls", folder_id, "--max", "200"], expect_json=True)
    if rc != 0:
        return [], err
    return (items if isinstance(items, list) else []), None


def _upload_or_update(local_file: Path, parent_id: str, existing_id: str | None = None, mime: str | None = None) -> tuple[dict | None, str | None]:
    if existing_id:
        args = ["mutate", "update", existing_id, str(local_file)]
    else:
        args = ["mutate", "upload", str(local_file), "--parent", parent_id]
    if mime:
        args.extend(["--mime-type", mime])
    rc, res, err = _run_gdrive(args, expect_json=True)
    if rc != 0:
        return None, err
    if isinstance(res, dict):
        return res, None
    return {"id": existing_id or ""}, None


def _collect_local_mtime(ag_home: Path, conv_id: str) -> float:
    latest = 0.0
    candidates = [
        ag_home / "conversations" / f"{conv_id}.db",
        ag_home / "conversations" / f"{conv_id}.db-wal",
        ag_home / "conversations" / f"{conv_id}.pb",
        ag_home / "annotations" / f"{conv_id}.pbtxt",
        ag_home / "chapter_titles" / f"{conv_id}.pb",
        ag_home / "implicit" / f"{conv_id}.pb",
    ]
    for p in candidates:
        if p.is_file():
            latest = max(latest, p.stat().st_mtime)
    brain_dir = ag_home / "brain" / conv_id
    if brain_dir.is_dir():
        for p in brain_dir.rglob("*"):
            if "scratch" in p.parts:
                continue
            if p.is_file():
                latest = max(latest, p.stat().st_mtime)
    return latest


def _stage_conversation(ag_home: Path, conv_id: str, stage_dir: Path) -> list[str]:
    """Copy a conversation safely into stage_dir using sqlite3.backup for .db files."""
    copied: list[str] = []

    conv_db = ag_home / "conversations" / f"{conv_id}.db"
    conv_pb = ag_home / "conversations" / f"{conv_id}.pb"
    if conv_db.is_file():
        dst_db = stage_dir / "conversations" / f"{conv_id}.db"
        dst_db.parent.mkdir(parents=True, exist_ok=True)
        try:
            src_conn = sqlite3.connect(f"{conv_db.as_uri()}?mode=ro", uri=True, timeout=10.0)
        except sqlite3.OperationalError:
            src_conn = sqlite3.connect(str(conv_db), timeout=10.0)
            src_conn.execute("PRAGMA query_only = ON")
        dst_conn = sqlite3.connect(str(dst_db))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()
        copied.append(f"conversations/{conv_id}.db")
    elif conv_pb.is_file():
        dst_pb = stage_dir / "conversations" / f"{conv_id}.pb"
        dst_pb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(conv_pb, dst_pb)
        copied.append(f"conversations/{conv_id}.pb")

    brain_dir = ag_home / "brain" / conv_id
    if brain_dir.is_dir():
        for src in sorted(brain_dir.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(brain_dir)
            if "scratch" in rel.parts or src.name.endswith(".lock"):
                continue
            dst = stage_dir / "brain" / conv_id / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(f"brain/{conv_id}/{rel.as_posix()}")

    for folder, ext in (("annotations", ".pbtxt"), ("chapter_titles", ".pb"), ("implicit", ".pb")):
        src = ag_home / folder / f"{conv_id}{ext}"
        if src.is_file():
            dst = stage_dir / folder / f"{conv_id}{ext}"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(f"{folder}/{conv_id}{ext}")

    return copied


def _scan_and_optionally_redact(stage_dir: Path, redact: bool) -> list[dict]:
    hits: list[dict] = []
    for p in sorted(stage_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in TEXT_SCAN_EXTS:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        rel = p.relative_to(stage_dir).as_posix()
        changed = False
        new_text = text
        for rule_id, pat in SECRET_PATTERNS:
            for m in pat.finditer(text):
                line_no = text[: m.start()].count("\n") + 1
                val = m.group(2) if pat.groups >= 2 else m.group(0)
                hits.append({"rule": rule_id, "file": rel, "line": line_no, "masked": _mask_secret(val)})
            if redact:
                if pat.groups >= 2:
                    replaced, count = pat.subn(lambda m: m.group(1) + _mask_secret(m.group(2)), new_text)
                else:
                    replaced, count = pat.subn(lambda m: _mask_secret(m.group(0)), new_text)
                if count:
                    new_text = replaced
                    changed = True
        if redact and changed:
            p.write_text(new_text, encoding="utf-8", newline="\n")
    return hits


def _parse_iso_ts(raw: str | None) -> float:
    if not raw:
        return 0.0
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _local_session_summary(ag_home: Path, conv_id: str) -> bool:
    return any([
        (ag_home / "conversations" / f"{conv_id}.db").is_file(),
        (ag_home / "conversations" / f"{conv_id}.pb").is_file(),
        (ag_home / "brain" / conv_id).is_dir(),
    ])


def _extract_bundle_safe(bundle_path: Path, dest_root: Path) -> list[str]:
    extracted: list[str] = []
    dest_resolved = dest_root.resolve()
    with tarfile.open(bundle_path, "r:gz") as tf:
        for member in tf.getmembers():
            if not (member.isfile() or member.isdir()):
                continue
            rel = Path(member.name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Unsafe tar entry path: {member.name}")
            if member.name == "manifest.json":
                continue
            target = (dest_resolved / rel).resolve()
            try:
                target.relative_to(dest_resolved)
            except ValueError as exc:
                raise ValueError(f"Escaping tar entry path: {member.name}") from exc
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                src_fh = tf.extractfile(member)
                if src_fh is None:
                    continue
                with src_fh, target.open("wb") as out_fh:
                    shutil.copyfileobj(src_fh, out_fh)
                extracted.append(rel.as_posix())
    return extracted


def _backup_local_session(ag_home: Path, conv_id: str) -> Path | None:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = ag_home / ".chat-sync-backups" / f"{conv_id}-{ts}"
    backed_any = False

    for folder, name in (
        ("conversations", f"{conv_id}.db"),
        ("conversations", f"{conv_id}.db-wal"),
        ("conversations", f"{conv_id}.db-shm"),
        ("conversations", f"{conv_id}.pb"),
        ("annotations", f"{conv_id}.pbtxt"),
        ("chapter_titles", f"{conv_id}.pb"),
        ("implicit", f"{conv_id}.pb"),
    ):
        src = ag_home / folder / name
        if src.is_file():
            dst = backup_dir / folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed_any = True

    brain_dir = ag_home / "brain" / conv_id
    if brain_dir.is_dir():
        dst_brain = backup_dir / "brain" / conv_id
        shutil.copytree(brain_dir, dst_brain, ignore=shutil.ignore_patterns("scratch", "*.lock"), dirs_exist_ok=True)
        backed_any = True

    return backup_dir if backed_any else None


def _check_ide_indexed(conv_id: str) -> str:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not csrf:
        return "UNKNOWN (run outside IDE LS env; reload Antigravity window if needed)"
    url = f"http://{addr}/product.v1.ConversationService/GetConversation"
    body = json.dumps({"conversationId": conv_id}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                return "INDEXED"
    except (urllib.error.URLError, TimeoutError, OSError):
        pass
    return "RELOAD_REQUIRED (execute Developer: Reload Window or restart Antigravity)"


def cmd_config(quota_project: str | None, clear: bool) -> int:
    if clear:
        if LOCAL_CFG_PATH.is_file():
            LOCAL_CFG_PATH.unlink()
        print(f"CONFIG: cleared {LOCAL_CFG_PATH}")
        return 0
    if quota_project is not None:
        qp = quota_project.strip()
        if not qp:
            print("ERROR: --quota-project cannot be empty (use --clear to remove).", file=sys.stderr)
            return 1
        _atomic_write(LOCAL_CFG_PATH, json.dumps({"quota_project_id": qp}, indent=2) + "\n")
        print(f"CONFIG: saved quota_project_id in {LOCAL_CFG_PATH}")
        return 0
    resolved = _resolve_quota_project(None)
    print(f"QUOTA_PROJECT: {resolved or 'NONE (using gdrive default)'}")
    print(f"CONFIG_FILE: {LOCAL_CFG_PATH}")
    return 0


def cmd_status(root: Path, conv_id: str | None) -> int:
    ag_home = _ag_home()
    cid = _resolve_conv_id(conv_id)
    git_mode = detect_git_mode(root)
    gdrive_bin = _find_gdrive_bin()
    print(f"AG_HOME: {ag_home}")
    print(f"GDRIVE_CLI: {'OK (' + gdrive_bin + ')' if gdrive_bin else 'MISSING'}")
    print(f"QUOTA_PROJECT: {_ACTIVE_QUOTA_PROJECT or 'default'}")
    sync_path = root.resolve() / SYNC_STATE_REL
    print(f"SYNC_FILE: {sync_path} (exists={'yes' if sync_path.is_file() else 'no'}, git={git_mode})")
    if cid:
        lock_file = ag_home / "presence" / f"{cid}.lock"
        present = _local_session_summary(ag_home, cid)
        print(f"CONVERSATION: {cid} (local={'PRESENT' if present else 'MISSING'}, lock={'ACTIVE' if lock_file.is_file() else 'NONE'})")
    state = load_sync_state(root)
    sessions = state.get("sessions") or {}
    print(f"TRACKED_SESSIONS: {len(sessions)}")
    for k, v in sorted(sessions.items()):
        print(f"  {k}: {v.get('direction')} @ {v.get('last_sync_at')} ({v.get('source_os')}/{v.get('source_host')})")
    return 0


def cmd_git_ignore(root: Path, mode: str) -> int:
    res = root.resolve()
    if mode == "track":
        print("GIT_MODE: track (no ignore entry added)")
        return 0
    target = Path(res / ".gitignore") if mode == "gitignore" else resolve_git_exclude(res)
    if target is None:
        print("ERROR: git repository not found for exclude mode", file=sys.stderr)
        return 1
    existing = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else ""
    lines = {l.strip().lstrip("/") for l in existing.splitlines() if l.strip()}
    if SYNC_STATE_REL in lines:
        print(f"GIT_MODE: {mode} (already present)")
        return 0
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    _atomic_write(target, f"{existing}{prefix}{SYNC_STATE_REL}\n")
    print(f"GIT_MODE: {mode} (added)")
    return 0


def cmd_export(
    root: Path,
    conv_id: str | None,
    project: str | None,
    redact: bool,
    allow_secrets: bool,
    force: bool,
    dry_run: bool,
) -> int:
    ag_home = _ag_home()
    cid = _resolve_conv_id(conv_id)
    if not cid:
        print("ERROR: pass --id <conversation-id> (or set ANTIGRAVITY_CONVERSATION_ID).", file=sys.stderr)
        return 1
    if not _local_session_summary(ag_home, cid):
        print(f"ERROR: conversation '{cid}' not found under {ag_home}", file=sys.stderr)
        return 4

    proj = _resolve_project_slug(root, project)
    host = socket.gethostname()
    os_name = platform.system().lower()
    state = load_sync_state(root)
    prev = (state.get("sessions") or {}).get(cid) or {}

    if not dry_run and prev:
        prev_host = prev.get("source_host")
        prev_ts = _parse_iso_ts(prev.get("last_sync_at"))
        local_ts = _collect_local_mtime(ag_home, cid)
        if prev_host and prev_host != host and prev.get("direction") == "export" and prev_ts > local_ts and not force:
            print(
                f"REMOTE_NEWER: '{cid}' was exported more recently by '{prev_host}' at {prev.get('last_sync_at')}. "
                "Run `read`/`import` first or pass `--force` to overwrite.",
                file=sys.stderr,
            )
            return 3

    with tempfile.TemporaryDirectory(prefix="chatsync-exp-") as tmp:
        tmp_dir = Path(tmp)
        stage_dir = tmp_dir / "stage"
        stage_dir.mkdir(parents=True, exist_ok=True)
        copied = _stage_conversation(ag_home, cid, stage_dir)
        hits = _scan_and_optionally_redact(stage_dir, redact=redact)
        if hits and not redact and not allow_secrets:
            print(f"SECRETS_FOUND: {len(hits)} potential secret pattern(s) detected before upload:", file=sys.stderr)
            for h in hits[:15]:
                print(f"  - {h['file']}:{h['line']} ({h['rule']}) -> {h['masked']}", file=sys.stderr)
            print("Re-run with `--redact` (recommended) or `--allow-secrets` after user confirmation.", file=sys.stderr)
            return 2

        transcript_staged = stage_dir / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl"
        transcript_sha = _sha256_file(transcript_staged) if transcript_staged.is_file() else ""
        manifest = {
            "schema_version": 1,
            "conversation_id": cid,
            "project": proj,
            "source_host": host,
            "source_os": os_name,
            "workspace": str(root.resolve()),
            "exported_at": _now_iso(),
            "transcript_sha256": transcript_sha,
            "files": copied,
        }
        (stage_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        bundle_path = tmp_dir / "session-bundle.tar.gz"
        with tarfile.open(bundle_path, "w:gz") as tf:
            for item in sorted(stage_dir.rglob("*")):
                if item.is_file():
                    tf.add(item, arcname=item.relative_to(stage_dir).as_posix())
        bundle_sha = _sha256_file(bundle_path)

        if dry_run:
            print(f"DRY_RUN: staged {len(copied)} files, bundle_sha256={bundle_sha}, transcript_sha256={transcript_sha or 'none'}, secret_hits={len(hits)}")
            return 0

        root_fid, err = _ensure_drive_folder(DRIVE_ROOT_FOLDER)
        if not root_fid:
            print(f"DRIVE_ERROR: {err}", file=sys.stderr)
            return 5
        proj_fid, err = _ensure_drive_folder(proj, parent_id=root_fid)
        if not proj_fid:
            print(f"DRIVE_ERROR: {err}", file=sys.stderr)
            return 5
        sess_fid, err = _ensure_drive_folder(cid, parent_id=proj_fid)
        if not sess_fid:
            print(f"DRIVE_ERROR: {err}", file=sys.stderr)
            return 5

        existing_children, err = _list_drive_children(sess_fid)
        if err:
            print(f"DRIVE_ERROR: {err}", file=sys.stderr)
            return 5
        by_name = {c.get("name"): c for c in existing_children if isinstance(c, dict)}

        remote_bundle = by_name.get("session-bundle.tar.gz") or {}
        if not force and remote_bundle.get("id"):
            if not prev:
                print(
                    f"REMOTE_NEWER: Drive already holds a bundle for '{cid}' (modified {remote_bundle.get('modifiedTime')}) with no local sync record. "
                    "Run `read`/`import` first or pass `--force` to overwrite.",
                    file=sys.stderr,
                )
                return 3
            rem_ts = _parse_iso_ts(str(remote_bundle.get("modifiedTime") or ""))
            if rem_ts > _parse_iso_ts(prev.get("last_sync_at")) + 5:
                print(
                    f"REMOTE_NEWER: Drive bundle modified at {remote_bundle.get('modifiedTime')} after last local sync ({prev.get('last_sync_at')}). "
                    "Use `read`/`import` or pass `--force`.",
                    file=sys.stderr,
                )
                return 3

        b_res, err = _upload_or_update(bundle_path, sess_fid, existing_id=remote_bundle.get("id"), mime="application/gzip")
        if err or not b_res:
            print(f"DRIVE_ERROR (bundle): {err}", file=sys.stderr)
            return 5
        bundle_fid = str(b_res.get("id") or remote_bundle.get("id") or "")

        transcript_fid = str((by_name.get("transcript.jsonl") or {}).get("id") or "")
        if transcript_staged.is_file():
            t_copy = tmp_dir / "transcript.jsonl"
            shutil.copy2(transcript_staged, t_copy)
            t_res, err = _upload_or_update(t_copy, sess_fid, existing_id=transcript_fid or None, mime="application/x-ndjson")
            if err or not t_res:
                print(f"DRIVE_ERROR (transcript): {err}", file=sys.stderr)
                return 5
            transcript_fid = str(t_res.get("id") or transcript_fid)

        if not bundle_fid or (transcript_staged.is_file() and not transcript_fid):
            refreshed, _ = _list_drive_children(sess_fid)
            ref_map = {str(c.get("name")): c for c in refreshed if isinstance(c, dict)}
            bundle_fid = bundle_fid or str((ref_map.get("session-bundle.tar.gz") or {}).get("id") or "")
            if transcript_staged.is_file():
                transcript_fid = transcript_fid or str((ref_map.get("transcript.jsonl") or {}).get("id") or "")

        state["project"] = proj
        state.setdefault("sessions", {})[cid] = {
            "last_sync_at": manifest["exported_at"],
            "direction": "export",
            "source_host": host,
            "source_os": os_name,
            "target_host": "google-drive",
            "workspace": manifest["workspace"],
            "drive_folder_id": sess_fid,
            "bundle_file_id": bundle_fid,
            "transcript_file_id": transcript_fid,
            "bundle_sha256": bundle_sha,
            "transcript_sha256": transcript_sha,
            "redacted": bool(redact and hits),
        }
        state_file = save_sync_state(root, state)
        print(f"EXPORTED: id={cid} project={proj} drive_folder_id={sess_fid} bundle_id={bundle_fid} transcript_id={transcript_fid or 'none'}")
        print(f"SHA256: bundle={bundle_sha} transcript={transcript_sha or 'none'}")
        print(f"SYNC_STATE: {state_file}")
        return 0


def cmd_list(root: Path, project: str | None, as_json: bool) -> int:
    proj = _resolve_project_slug(root, project)
    state = load_sync_state(root)
    local_sessions = state.get("sessions") or {}

    root_fid, err = _find_drive_folder(DRIVE_ROOT_FOLDER)
    if err:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5
    if not root_fid:
        print(f"EMPTY: '{DRIVE_ROOT_FOLDER}' not found in Drive.")
        return 0
    proj_fid, err = _find_drive_folder(proj, parent_id=root_fid)
    if err:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5
    if not proj_fid:
        print(f"EMPTY: project folder '{proj}' not found under '{DRIVE_ROOT_FOLDER}'.")
        return 0

    children, err = _list_drive_children(proj_fid)
    if err:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5

    rows = []
    for item in children:
        if not isinstance(item, dict) or item.get("mimeType") != "application/vnd.google-apps.folder":
            continue
        cid = str(item.get("name") or "")
        meta = local_sessions.get(cid) or {}
        rows.append({
            "id": cid,
            "drive_folder_id": item.get("id"),
            "modifiedTime": item.get("modifiedTime"),
            "last_sync_at": meta.get("last_sync_at"),
            "direction": meta.get("direction"),
            "source_host": meta.get("source_host"),
            "source_os": meta.get("source_os"),
        })

    if as_json:
        print(json.dumps({"project": proj, "sessions": rows}, indent=2))
        return 0
    if not rows:
        print(f"EMPTY: no sessions under {DRIVE_ROOT_FOLDER}/{proj}")
        return 0
    for r in rows:
        origin = f"{r['source_os']}/{r['source_host']}" if r.get("source_host") else "unknown-host"
        print(f"{r['id']}\t{r.get('last_sync_at') or r.get('modifiedTime')}\t{origin}\tfolder={r['drive_folder_id']}")
    return 0


def _resolve_remote_session_files(proj: str, cid: str) -> tuple[str | None, dict[str, dict], str | None]:
    root_fid, err = _find_drive_folder(DRIVE_ROOT_FOLDER)
    if err or not root_fid:
        return None, {}, err or f"Drive folder '{DRIVE_ROOT_FOLDER}' not found."
    proj_fid, err = _find_drive_folder(proj, parent_id=root_fid)
    if err or not proj_fid:
        return None, {}, err or f"Drive folder '{DRIVE_ROOT_FOLDER}/{proj}' not found."
    sess_fid, err = _find_drive_folder(cid, parent_id=proj_fid)
    if err or not sess_fid:
        return None, {}, err or f"Session '{cid}' not found in Drive under '{proj}'."
    children, err = _list_drive_children(sess_fid)
    if err:
        return None, {}, err
    return sess_fid, {str(c.get("name")): c for c in children if isinstance(c, dict)}, None


def cmd_read(root: Path, conv_id: str | None, project: str | None, out_path: str | None) -> int:
    cid = _resolve_conv_id(conv_id)
    if not cid:
        print("ERROR: pass --id <conversation-id>.", file=sys.stderr)
        return 1
    proj = _resolve_project_slug(root, project)
    sess_fid, by_name, err = _resolve_remote_session_files(proj, cid)
    if err or not sess_fid:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5
    tr = by_name.get("transcript.jsonl")
    if not tr or not tr.get("id"):
        print(f"ERROR: transcript.jsonl not found in Drive folder {sess_fid}", file=sys.stderr)
        return 4

    dest = Path(out_path).resolve() if out_path else (_ag_home() / ".chat-sync-cache" / f"{cid}-transcript.jsonl")
    dest.parent.mkdir(parents=True, exist_ok=True)
    rc, _, err = _run_gdrive(["readonly", "download", str(tr["id"]), "--out", str(dest)], expect_json=False)
    if rc != 0:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5
    print(f"READ_SAVED: {dest} (sha256={_sha256_file(dest)})")
    return 0


def cmd_restore(root: Path, conv_id: str | None, project: str | None, force: bool) -> int:
    ag_home = _ag_home()
    cid = _resolve_conv_id(conv_id)
    if not cid:
        print("ERROR: pass --id <conversation-id>.", file=sys.stderr)
        return 1
    lock_file = ag_home / "presence" / f"{cid}.lock"
    if lock_file.is_file() and not force:
        print(
            f"ACTIVE_LOCK: '{cid}' appears open ({lock_file}). Close/switch away from that conversation or pass `--force`.",
            file=sys.stderr,
        )
        return 3

    proj = _resolve_project_slug(root, project)
    sess_fid, by_name, err = _resolve_remote_session_files(proj, cid)
    if err or not sess_fid:
        print(f"DRIVE_ERROR: {err}", file=sys.stderr)
        return 5
    bundle_meta = by_name.get("session-bundle.tar.gz")
    if not bundle_meta or not bundle_meta.get("id"):
        print(f"ERROR: session-bundle.tar.gz not found in Drive folder {sess_fid}", file=sys.stderr)
        return 4

    remote_ts = _parse_iso_ts(str(bundle_meta.get("modifiedTime") or ""))
    local_mtime = _collect_local_mtime(ag_home, cid)
    if local_mtime > 0 and remote_ts > 0 and local_mtime > remote_ts + 5 and not force:
        local_iso = datetime.fromtimestamp(local_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print(
            f"LOCAL_NEWER: local files for '{cid}' ({local_iso}) are newer than Drive bundle ({bundle_meta.get('modifiedTime')}). "
            "Export first or pass `--force` (a backup will still be created).",
            file=sys.stderr,
        )
        return 4

    with tempfile.TemporaryDirectory(prefix="chatsync-imp-") as tmp:
        dl_bundle = Path(tmp) / "session-bundle.tar.gz"
        rc, _, err = _run_gdrive(["readonly", "download", str(bundle_meta["id"]), "--out", str(dl_bundle)], expect_json=False)
        if rc != 0:
            print(f"DRIVE_ERROR: {err}", file=sys.stderr)
            return 5

        manifest = {}
        with tarfile.open(dl_bundle, "r:gz") as tf:
            try:
                mf = tf.extractfile("manifest.json")
                if mf:
                    manifest = json.loads(mf.read().decode("utf-8", errors="replace"))
            except KeyError:
                pass

        src_os = str(manifest.get("source_os") or "unknown")
        cur_os = platform.system().lower()
        backup_dir = _backup_local_session(ag_home, cid)
        for wal_ext in (".db-wal", ".db-shm"):
            (ag_home / "conversations" / f"{cid}{wal_ext}").unlink(missing_ok=True)
        extracted = _extract_bundle_safe(dl_bundle, ag_home)
        bundle_sha = _sha256_file(dl_bundle)

        state = load_sync_state(root)
        state["project"] = proj
        state.setdefault("sessions", {})[cid] = {
            "last_sync_at": _now_iso(),
            "direction": "restore",
            "source_host": manifest.get("source_host", "unknown"),
            "source_os": src_os,
            "target_host": socket.gethostname(),
            "target_os": cur_os,
            "workspace": str(root.resolve()),
            "drive_folder_id": sess_fid,
            "bundle_file_id": str(bundle_meta["id"]),
            "transcript_file_id": str((by_name.get("transcript.jsonl") or {}).get("id") or ""),
            "bundle_sha256": bundle_sha,
            "transcript_sha256": manifest.get("transcript_sha256", ""),
        }
        state_file = save_sync_state(root, state)
        idx_status = _check_ide_indexed(cid)

        print(f"RESTORED: id={cid} files={len(extracted)} backup={backup_dir or 'none'}")
        if src_os != "unknown" and src_os != cur_os:
            print(f"OS_NOTICE: exported on '{src_os}' ({manifest.get('workspace')}), restored on '{cur_os}'; `read` transcript fallback remains available if native workspace paths differ.")
        print(f"IDE_INDEX: {idx_status}")
        print(f"SYNC_STATE: {state_file}")
        return 0


def main() -> int:
    global _ACTIVE_QUOTA_PROJECT
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Sync Antigravity chat sessions via Google Drive CLI.")
    parser.add_argument("--quota-project", help="Optional GCP project ID for gdrive --quota_project_id.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cfg = sub.add_parser("config")
    p_cfg.add_argument("--quota-project", dest="cfg_quota_project")
    p_cfg.add_argument("--clear", action="store_true")

    p_st = sub.add_parser("status")
    p_st.add_argument("--root", default=".")
    p_st.add_argument("--id")
    p_st.add_argument("--quota-project", dest="sub_quota_project")

    p_gi = sub.add_parser("git-ignore")
    p_gi.add_argument("--root", default=".")
    p_gi.add_argument("--mode", choices=("track", "gitignore", "exclude"), required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--root", default=".")
    p_exp.add_argument("--id")
    p_exp.add_argument("--project")
    p_exp.add_argument("--quota-project", dest="sub_quota_project")
    p_exp.add_argument("--redact", action="store_true")
    p_exp.add_argument("--allow-secrets", action="store_true")
    p_exp.add_argument("--force", action="store_true")
    p_exp.add_argument("--dry-run", action="store_true")

    p_ls = sub.add_parser("list")
    p_ls.add_argument("--root", default=".")
    p_ls.add_argument("--project")
    p_ls.add_argument("--quota-project", dest="sub_quota_project")
    p_ls.add_argument("--json", action="store_true")

    p_rd = sub.add_parser("read")
    p_rd.add_argument("--root", default=".")
    p_rd.add_argument("--id", required=True)
    p_rd.add_argument("--project")
    p_rd.add_argument("--quota-project", dest="sub_quota_project")
    p_rd.add_argument("--out")

    for name in ("restore", "import"):
        p_res = sub.add_parser(name)
        p_res.add_argument("--root", default=".")
        p_res.add_argument("--id", required=True)
        p_res.add_argument("--project")
        p_res.add_argument("--quota-project", dest="sub_quota_project")
        p_res.add_argument("--force", action="store_true")

    args = parser.parse_args()
    if args.cmd == "config":
        return cmd_config(args.cfg_quota_project or args.quota_project, args.clear)

    _ACTIVE_QUOTA_PROJECT = _resolve_quota_project(getattr(args, "sub_quota_project", None) or args.quota_project)
    root = Path(args.root)
    if args.cmd == "status":
        return cmd_status(root, args.id)
    if args.cmd == "git-ignore":
        return cmd_git_ignore(root, args.mode)
    if args.cmd == "export":
        return cmd_export(root, args.id, args.project, args.redact, args.allow_secrets, args.force, args.dry_run)
    if args.cmd == "list":
        return cmd_list(root, args.project, args.json)
    if args.cmd == "read":
        return cmd_read(root, args.id, args.project, args.out)
    if args.cmd in ("restore", "import"):
        return cmd_restore(root, args.id, args.project, args.force)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

