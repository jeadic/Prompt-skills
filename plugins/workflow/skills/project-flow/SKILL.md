---
name: project-flow
description: >-
  Use ONLY when explicitly invoked by name (`/project-flow`, "usa
  project-flow", "inicia flujo de proyecto", "siguiente fase del proyecto") to
  orchestrate a stateful, phase-by-phase software lifecycle (`init`, `design`,
  `context`, `implement`, `verify`, `release`) using profiles (`full`,
  `feature`, `release`), automatic skip rules, human approval gates, and
  `.agents/project-flow.json`. Never auto-trigger on normal single-task
  coding, debugging, refactoring, standalone audit, or release prompts.
---

# Project Flow

Orchestrate end-to-end project phases by routing each applicable phase to its specialized skill while persisting phase progress in `<project_root>/.agents/project-flow.json`.

## Activation & Guardrails

- **Explicit invocation only**: Run ONLY when explicitly invoked (`/project-flow`, `"usa project-flow"`, `"inicia flujo de proyecto"`, `"siguiente fase del proyecto"`). Never auto-trigger on single-task coding, audit, or release prompts.
- **No bloat**: Apply auto-skip heuristics strictly; never force phases that do not match the project signals.
- **`strict-code` / `tan` aware**: Respect active locks across phase transitions (only unlock `strict-code` at Gate 1 when the user confirms).

## Pre-Flight & State Setup

Run helper commands with `python3` (`py -3` on Windows if `python3` is a stub):

1. **Inspect state & available skills**:
   - Resolve `<project_root>` (active workspace or `git rev-parse --show-toplevel`; if no project exists yet, start at `init` -> `prefold`).
   - Run `python3 "<skill-dir>/scripts/flow_ctl.py" status --root "<project_root>"` and `detect-skills --root "<project_root>"`.
2. **Initialize state (first run only)**:
   - Choose profile (`full`, `feature`, or `release`) and run `flow_ctl.py init --root "<project_root>" --profile <profile>`.
   - Ask once how `.agents/project-flow.json` should be handled in Git (`[1]` track, `[2]` `.gitignore`, `[3]` `.git/info/exclude`) and run `flow_ctl.py git-ignore --root "<project_root>" --mode <track|gitignore|exclude>`.

## Phase Pipeline & Gates

See [phase-pipeline.md](./references/phase-pipeline.md) for full skip rules and [state-and-fallbacks.md](./references/state-and-fallbacks.md) when any skill reports `MISSING`:

1. **`init`**: `prefold` -> `repo-flow` *(skipped in `feature`/`release` or when folder/git already set)*.
2. **`design`**: `grill-me` *(+ optional `strict-code` / `tan`)*. **Gate 1 (`design -> implement`)**: stop, summarize spec, and wait for user approval + `--approve-gate`.
3. **`context`**: `memory` + `memory-graf` *(skipped if `< 25` code files)* + optional `caveman`/`cavedeep`.
4. **`implement`**: optional `code-model-router` *(explicit opt-in)*, `frontend-design` + `modern-web-design-guidelines` *(if web UI)*, `uli` *(if `install.sh`)*.
5. **`verify`**: `docker-test-lab` *(if Linux/Docker target)*, `web-design-guidelines` *(if web UI)*, `security-audit` (`feature`) or `deep-security-audit` (`full`/`release`). **Gate 2 (`verify -> release`, `full`/`release` only)**: wait for user approval + `--approve-gate`.
6. **`release`**: `repo-flow` (`DEV_LOG.md`, `CHANGELOG.md`, `stable`, tag) + refresh `memory`/`memory-graf`.

Update transitions via `flow_ctl.py set-phase --root "<project_root>" --phase <phase> --status <pending|in_progress|awaiting_approval|completed|skipped> [--approve-gate]`.

## Verification

- Before ending any turn or phase, run `python3 "<skill-dir>/scripts/flow_ctl.py" status --root "<project_root>"` and confirm `.agents/project-flow.json` reflects the exact phase, gates, and Git ignore choice.

