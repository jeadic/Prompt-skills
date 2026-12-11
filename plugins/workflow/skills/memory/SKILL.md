---
name: memory
description: >-
  Use when reading, saving, updating, compacting, or forgetting persistent
  per-project memory in `.agents/memory.md` (e.g., "recuerda esto", "guarda en
  memoria", "consulta memoria", "olvida de memoria", "compacta memoria", "project memory").
  Stores project decisions, commands, and context without credentials.
---

# Project Memory

Maintain concise, consolidated per-project memory in `<project_root>/.agents/memory.md` on demand (no global store, no auto-hook).

## Workflow

1. **Resolve project root**:
   - Use the active workspace root (or `git rev-parse --show-toplevel`, else active project CWD). Refuse to write if no project directory is scoped.
2. **Read existing memory first**:
   - Check `<project_root>/.agents/memory.md` before answering memory queries or writing updates.
   - If `<project_root>/graphify-out/graph.json` exists (or `memory-graf` is active), query the structural graph for symbol/dependency lookups instead of scanning the repo or duplicating graph data inside `.agents/memory.md`.
   - Treat entries as historical context: if current code contradicts a memory note, **current code wins** and offer to update the stale note.
3. **First-time Git preference** *(only when creating `.agents/memory.md` for the first time inside a Git repo)*:
   - Ask once how `.agents/memory.md` should be handled in Git:
     - `[1]` Tracked in Git (shared across machines/team; zero secrets)
     - `[2]` Ignored in `.gitignore`
     - `[3]` Ignored locally only in `.git/info/exclude`
   - Apply choice with `python3 "<skill-dir>/scripts/memory_ctl.py" git-ignore --root "<project_root>" --mode <track|gitignore|exclude>`.
4. **Consolidate & write safely** *(never blind-append)*:
   - Keep fixed sections (`## Stack & Commands`, `## Decisions`, `## Gotchas & Debt`, `## Preferences`) with dated telegraphic bullets (`YYYY-MM-DD`).
   - Replace or compact outdated bullets so the file stays within `3072` bytes (~80 lines).
   - **Never store secrets**, passwords, tokens, `.env` values, or private credentials.
   - Pipe updated Markdown into `memory_ctl.py`:
     `python3 "<skill-dir>/scripts/memory_ctl.py" write --root "<project_root>"`
     - Exit `2` (`BLOCKED`): remove flagged credential pattern and retry.
     - Exit `3` (`OVER_BUDGET`): compact/prune stale entries and retry.
     - *(Fallback if Python is unavailable)*: manually verify zero secrets and `<= 3 KB` before writing `.agents/memory.md`.
5. **Verify**:
   - Run `python3 "<skill-dir>/scripts/memory_ctl.py" status --root "<project_root>"` and confirm file size, budget `%`, and Git ignore state match user intent.
