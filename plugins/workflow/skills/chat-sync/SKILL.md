---
name: chat-sync
description: >-
  Use ONLY when explicitly invoked (`/chat-sync`, "usa chat-sync", "exporta
  este chat a drive", "importa chat desde drive") to export, list, read, or
  import/restore Antigravity chat sessions (`conversations/*.db`, `brain/`,
  `transcript.jsonl`) via Google Drive (`gdrive` CLI) and `.agents/chat-sync.json`.
  Never auto-trigger on normal coding or generic Google Drive requests (defer
  generic Drive tasks to `gdrive`).
---

# Chat Sync

Sync Antigravity chat sessions across machines via Google Drive cloud storage (`gdrive` CLI) with **0 LLM tokens** spent copying files and anti-overwrite tracking in `<project_root>/.agents/chat-sync.json`.

## Activation & Guardrails

- **Explicit invocation only**: Run only when explicitly invoked (`/chat-sync`, `"exporta/importa chat a drive"`). Defer generic Drive file tasks to `gdrive` and project decision notes to `memory`.
- **Non-destructive**: `export` and `read` never alter original files in `~/.gemini/antigravity/`; `import`/`restore` always writes a backup to `.chat-sync-backups/` first. Never touch `conversation_summaries.db`, `presence/*.lock`, or `scratch/`.

## Pre-Flight

Run helper commands with `python3` (`py -3` on Windows if `python3` is a stub):

1. Check `gdrive --version` (follow `gdrive` skill auth/`AGY_ACCOUNT`, optional `--quota-project` via `config --quota-project <id>` on shared `403 RATE_LIMIT_EXCEEDED`, and `ask_custom_permission` for `gdrive.write`; see [drive-protocol.md](./references/drive-protocol.md)).
2. Check local sync state: `python3 "<skill-dir>/scripts/chat_sync_ctl.py" status --root "<project_root>" --id "<conversation_id>"`.
3. On first `.agents/chat-sync.json` creation in a Git repo, ask once (`[1]` track in Git/Forgejo, `[2]` `.gitignore`, `[3]` `.git/info/exclude`) and run `chat_sync_ctl.py git-ignore --root "<project_root>" --mode <track|gitignore|exclude>`.

## Workflows

- **Export (`export`)**: `chat_sync_ctl.py export --root "<project_root>" --id "<conversation_id>"`
  - Uses `sqlite3.backup()` for live WAL-safe snapshot + `brain/<id>/` (no `scratch/`), `annotations/`, `chapter_titles/`, `implicit/`, and standalone `transcript.jsonl`.
  - Exit `2` (`SECRETS_FOUND`): stop, show masked hits, and ask user to re-run with `--redact` or `--allow-secrets`. Exit `3` (`REMOTE_NEWER`): warn before `--force`.
- **List (`list`) & Read (`read`)**:
  - `chat_sync_ctl.py list --root "<project_root>"` lists sessions in `Antigravity-Chats/<project>/`.
  - `chat_sync_ctl.py read --root "<project_root>" --id "<id>"` downloads only `transcript.jsonl` (safe live read Mac <-> Windows, no IDE reload).
- **Import / Restore (`import` or `restore`)**: `chat_sync_ctl.py import --root "<project_root>" --id "<id>"`
  - Checks lock/mtime guards ([restore-and-safety.md](./references/restore-and-safety.md)), backs up local session, extracts bundle, checks `ConversationService`, and tells user to run `Developer: Reload Window` if reload is required.

## Verification

- Run `chat_sync_ctl.py status --root "<project_root>" --id "<id>"` after `export` or `import`/`restore` and report Drive file/folder IDs, `sha256`, backup path (on restore), and reload status.

