# Google Drive Protocol & Sync Registry

## 1. Cloud Hierarchy (Zero Local Drive Folder)

All uploads and downloads run directly against Google Drive via the `gdrive` CLI:

```text
Antigravity-Chats/
└── <project-slug>/
    └── <conversation-id>/
        ├── session-bundle.tar.gz   # atomic sqlite3.backup + brain (no scratch/locks) + annotations/titles/implicit + manifest.json
        └── transcript.jsonl        # standalone readable log for cross-OS `read`
```

- Existing files are updated **in place** (`gdrive mutate update <file_id> ...`) so Drive never accumulates duplicate files across exports.

## 2. Sync Registry (`.agents/chat-sync.json`)

Committed to Git/Forgejo (when user chooses `track`) or ignored locally (`gitignore`/`exclude`), storing per-session sync state **outside** `.agents/memory.md`:

```json
{
  "schema_version": 1,
  "project": "my-project",
  "sessions": {
    "<conversation-id>": {
      "last_sync_at": "2026-12-19T18:00:00Z",
      "direction": "export",
      "source_host": "PC-OFFICE",
      "source_os": "windows",
      "target_host": "google-drive",
      "drive_folder_id": "...",
      "bundle_file_id": "...",
      "transcript_file_id": "...",
      "bundle_sha256": "...",
      "transcript_sha256": "..."
    }
  }
}
```

## 3. `gdrive` Auth, Quota Project & Sandbox Grants

- Confirm `gdrive --version` works first (uses the user's connected `gdrive` plugin account; prefix `AGY_ACCOUNT=<account>` on macOS/Linux or `$env:AGY_ACCOUNT = "<account>"` in Windows PowerShell if multiple accounts exist).
- If `gdrive` returns `403 RATE_LIMIT_EXCEEDED` on the plugin's shared GCP project, configure a personal GCP project ID once (stored outside Git in `~/.gemini/config/chat-sync.json`, or via `CHAT_SYNC_QUOTA_PROJECT` / `--quota-project`):
  `python3 "<skill-dir>/scripts/chat_sync_ctl.py" config --quota-project "<gcp_project_id>"`
- If a `mutate` call (`mkdir`, `upload`, `update`) returns a sandbox policy denial naming `gdrive.write(...)`, request `ask_custom_permission` with `gdrive.write({"id":"*"})` (fallback to the exact grant from the error) and retry once granted.

