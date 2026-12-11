---
name: code-model-router
description: >-
  Use ONLY when explicitly invoked by name (`/code-model-router`, "usa
  code-model-router") or when the user explicitly asks to split architecture
  skeleton vs. implementation across model tiers. Routes T1 heavy skeleton
  design, T2 fast bounded implementation/tests, and T3 lite boilerplate/triage
  across model tiers. Never auto-trigger on ordinary coding, debugging, or
  refactoring requests.
---

# Code Model Router

Route software tasks across 3 capability tiers (`T1` heavy skeleton, `T2` fast code/tests, `T3` lite boilerplate/triage) to cut token cost without sacrificing architectural quality.

## Activation & Guardrails

- **Explicit invocation only**: Run ONLY when the user explicitly invokes `code-model-router` or asks to split skeleton vs. code across models. Never auto-trigger on ordinary coding requests.
- **Anti-waste threshold**: If the task is `< ~40` lines in a single straightforward file, ask/execute directly instead of splitting across tiers (see [tiers-and-config.md](./references/tiers-and-config.md)).
- **`strict-code` aware**: T1 read-only skeleton design is allowed while locked; T2/T3 file writes and writing `.agents/skeleton-handoff.md` wait for `unlock-code`.
- **Soft integrations**: If `graphify-out/graph.json` exists (`memory-graf`), query symbols/callers during T1 design; keep handoff contracts telegraphic (`caveman`-style).

## Tiers & Config

See [tiers-and-config.md](./references/tiers-and-config.md) for the full tier table (`T1`: `pro`/`opus`, `T2`: `flash`/`sonnet`, `T3`: `flash_lite`/`haiku`) and overrides. Check project config and graph availability first (`py -3` on Windows if `python3` is a stub):

```bash
python3 "<skill-dir>/scripts/router_ctl.py" config --root "<project_root>"
```

## Workflow

1. **T1 — Skeleton & Partition**:
   - Design architecture, file paths, signatures, types, invariants, edge cases, and disjoint `OWNED_FILES` slices.
   - If the coordinator already runs on T1 (e.g. `pro` / strong model), produce the skeleton directly — never spawn a redundant T1 subagent.
2. **Choose Handoff Mode** *(templates and subagent bounds in [handoff-formats.md](./references/handoff-formats.md))*:
   - **Mode A (Subagent `Model` supported)**: Spawn write-enabled T2 and/or T3 subagents (parallel for disjoint files) with inline telegraphic contracts and zero temp repo files.
   - **Mode B (No `Model` selector or `--handoff`)**: Write compact `.agents/skeleton-handoff.md` (`<= 2048` bytes) via `router_ctl.py write-handoff --root "<project_root>"`, verify with `check-handoff`, offer `git-ignore --mode exclude`, and pause for the user to switch model and resume.
3. **Integrate & Verify**:
   - Coordinator verifies generated code against T1 invariants, runs project tests/lint/typecheck, cleans up any Mode B file (`router_ctl.py clean-handoff --root "<project_root>"`), and checks `router_ctl.py status --root "<project_root>"`.

