# Handoff Formats & Subagent Boundaries

## Subagent Role Boundaries

- **T1 Planner** *(only spawn if current session runs on a lighter tier than T1)*:
  - Read-only (`EnableWriteTools: false` in Antigravity; `Explore`/read-only `Agent` in Claude Code), `Model: pro` / `model: opus`.
  - Returns only a compact skeleton contract (no full implementations).
- **T2 Implementer**:
  - Write-enabled (`EnableWriteTools: true` in Antigravity; write-capable `Agent` in Claude Code), `Model: flash` / `model: sonnet`.
  - Strictly scoped to its `OWNED_FILES` + corresponding unit tests. Never edits shared/unassigned files.
  - When splitting across multiple independent modules, assign **disjoint** `OWNED_FILES` per subagent and invoke in parallel.
- **T3 Lite Worker**:
  - Write-enabled for boilerplate/docstrings/renames, or read-only for test/lint log triage.
  - `Model: flash_lite` / `model: haiku`. Returns changed files or concise failure root-cause slice.

## Mode A — Inline Subagent Contract (Zero Temp Files)

Pass this telegraphic block inside the subagent prompt (`invoke_subagent` `Prompt` / `Agent` `prompt`):

```text
ROLE: T2 Implementer (or T3 Lite Worker)
OWNED_FILES: <exact paths — edit ONLY these>
DO_NOT_TOUCH: <shared configs/contracts outside scope>
SIGNATURES & TYPES:
- <exact function/class/interface signatures>
INVARIANTS & EDGE CASES:
- <constraints, error handling, security bounds>
TESTS_TO_RUN:
- <exact command>
RETURN: modified file list + command exit/pass summary (no prose).
```

## Mode B — Manual Switch File (`.agents/skeleton-handoff.md`, `<= 2048` bytes)

Use ONLY when subagent model selection is unavailable or the user explicitly passes `--handoff`:

```markdown
# Skeleton Handoff
- **Goal**: <1-line goal>
- **Next tier**: T2 (`flash`/`sonnet`) — switch model in chat and say: `Implement per .agents/skeleton-handoff.md`

## Files & Signatures
- `<path/file.ext>`: `<fn(args) -> ret>`, `<invariants>`

## Verification
- `<exact test/lint command>`
```

Pipe via `router_ctl.py write-handoff --root "<project_root>"`, optionally ignore via `git-ignore --mode exclude`, and remove with `clean-handoff` after Mode B finishes.

