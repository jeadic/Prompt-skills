# Safety, Anti-Overwrite Guards & Restore Behavior

## 1. Non-Destructive Scope

- `export` and `read` **never modify** original files under `~/.gemini/antigravity/`.
- `chat-sync` never reads/writes `conversation_summaries.db`, `presence/*.lock`, or `brain/<id>/scratch/`.
- When restoring/importing, existing local files for `<id>` are backed up first to `~/.gemini/antigravity/.chat-sync-backups/<id>-<timestamp>/`.

## 2. Anti-Overwrite & Secret-Scan Exit Codes

| Exit | Signal | Meaning & Required Action |
|---:|---|---|
| `2` | `SECRETS_FOUND` | Pre-upload scan matched tokens/keys/passwords in text artifacts. **Ask user**: re-run with `--redact` (masks secrets as `ab****yz` in upload copy) or `--allow-secrets`. |
| `3` | `REMOTE_NEWER` / `ACTIVE_LOCK` | Another host exported a newer Drive bundle (`REMOTE_NEWER`, or Drive already has a bundle with no local sync record) or `<id>.lock` is open (`ACTIVE_LOCK`). Warn user before using `--force`. |
| `4` | `LOCAL_NEWER` / `NOT_FOUND` | Target PC has local turns newer than Drive's bundle (`LOCAL_NEWER`) or requested file/session is missing. Export local changes first or pass `--force` (backup still kept). |
| `5` | `DRIVE_ERROR` | `gdrive` CLI missing, unauthenticated, sandbox permission denied (`ask_custom_permission`), or Drive API error. |

## 3. Cross-OS (`Windows` <-> `macOS`) & IDE Reload

- **`read` mode** (`chat_sync_ctl.py read --id <id>`): Downloads only `transcript.jsonl` into `~/.gemini/antigravity/.chat-sync-cache/<id>-transcript.jsonl` (never touches `.agents/` or active `.db`/`.pb`). Safe to run live while Antigravity is open on any OS; zero IDE reload needed.
- **`import` / `restore` mode**: Restores full session files (`.db`/`.pb` — unlinking stale `-wal`/`-shm` after backup, `brain/<id>/`, `annotations/`, `chapter_titles/`, `implicit/`), checks `ConversationService/GetConversation`, and prompts the user to run **`Developer: Reload Window`** (or restart Antigravity) if the restored session is not yet indexed in the sidebar.
- Note: `.pb`/`.db` payloads can embed origin workspace paths (`D:\...` vs `<mac-home>/...`); if native UI reopening hits path differences across OSes, fall back to `read`.

