---
name: memory-graf
description: >-
  Use when building, updating, or querying a local AST-only structural code
  graph (`graphify-out/`) via `graphifyy` to trace symbols, callers, callees,
  dependency chains, importers, or tests before grepping or reading whole files
  (e.g., "memory-graf", "grafo de codigo", "callers of", "quien llama a",
  "rebuild code graph", "query code graph"). Defaults to zero-LLM-token
  tree-sitter AST extraction.
---

# Memory Graf

Maintain and query a local structural code graph in `<project_root>/graphify-out/` via `graphifyy` to cut search tokens before reading files.

## Guardrails

- **AST-only default (0 LLM tokens)**: Run `build` and `update` in deterministic tree-sitter code mode. Never run LLM semantic extraction on docs, PDFs, or images unless the user explicitly passes `--docs` or requests semantic extraction.
- **Standalone & `memory`-safe**: Works with zero dependency on `memory`. Never dump nodes, edges, or `GRAPH_REPORT.md` into `<project_root>/.agents/memory.md` (`3072`-byte cap).
- **`strict-code` aware**: `status` and `lookup` are read-only; `build` and `update` write `graphify-out/` and require unlocked code mode when `strict-code` is active.
- **Small-repo rule**: If `<project_root>` has under ~25 code files or is docs-only (no code AST nodes), prefer direct `rg`/targeted reads unless the user explicitly asks for a graph.

## Workflow

1. **Resolve root & inspect status**:
   - Resolve `<project_root>` (active workspace or `git rev-parse --show-toplevel`).
   - Run `python3 "<skill-dir>/scripts/memory_graf_ctl.py" status --root "<project_root>"` (use `py -3` on Windows if `python3` is a stub).
   - If `RUNNER: MISSING`, ask the user to install `graphifyy` (`uv tool install graphifyy` or `pipx install graphifyy`) and fall back to targeted search until installed.
2. **First-time Git preference** *(only when `graphify-out/` is missing inside a Git repo)*:
   - Ask once how `graphify-out/` should be handled in Git: `[1]` tracked, `[2]` `.gitignore`, or `[3]` `.git/info/exclude`.
   - Apply via `memory_graf_ctl.py git-ignore --root "<project_root>" --mode <track|gitignore|exclude>`.
3. **Build or incrementally refresh**:
   - Initial AST build: `memory_graf_ctl.py build --root "<project_root>"` (add `--viz` only if `graph.html` is requested; `--docs` only if user explicitly asks for doc/media semantic pass).
   - After code edits: `memory_graf_ctl.py update --root "<project_root>"` (incremental AST refresh, 0 LLM tokens).
4. **Query graph before grepping or reading whole files**:
   - Run surgical lookups via `memory_graf_ctl.py lookup --root "<project_root>" <subcommand> [args...]` and read only the reported `file:line` ranges.
   - Prefer terse lookups (`def`, `callers`, `callees`, `chain`, `importers`, `tests`, `outline`) over broad `query --budget 1500`; see [commands-and-modes.md](./references/commands-and-modes.md).
5. **Soft coordination with `.agents/memory.md`** *(only if `<project_root>/.agents/memory.md` exists)*:
   - Read `.agents/memory.md` for human decisions/commands/gotchas.
   - If missing a pointer, optionally add one telegraphic line under `## Stack & Commands` via `memory` (`- YYYY-MM-DD: Code graph in graphify-out/ (AST-only); query via memory-graf, refresh with update.`).
   - Current source code and fresh `graph.json` override stale memory notes.

## Verification

- Run `memory_graf_ctl.py status --root "<project_root>"` after any `build`, `update`, or `git-ignore` change and confirm `GRAPH: OK` (with updated timestamp/counts) and `GIT_IGNORE` match user intent.

