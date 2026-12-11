# Phase Pipeline, Profiles & Skip Rules

## 1. Profiles

- **`full`** *(new project or major overhaul)*: Runs `init` -> `design` -> `context` -> `implement` -> `verify` -> `release`.
- **`feature`** *(adding/changing a feature in an existing repo)*: Runs `design` -> `context` -> `implement` -> `verify` (+ updates `DEV_LOG.md` via `repo-flow` if repo uses it).
- **`release`** *(pre-production audit & shipping)*: Runs `verify` -> `release`.

## 2. Phase-to-Skill Routing & Auto-Skip Heuristics

Read the matching skill's `SKILL.md` (from `detect-skills` path) right when entering each phase:

| Phase | Primary Skills | Auto-Skip When |
|---|---|---|
| `init` | `prefold` -> `repo-flow` | Skip `prefold` if folder & `.git` already exist; skip `repo-flow` init if `DEV_LOG.md` + `develop` already configured. |
| `design` | `grill-me` *(+ optional `strict-code` / `tan`)* | Never skip in `full`; skip only if user explicitly supplies a complete spec or asks to jump straight to `implement`. |
| `context` | `memory`, `memory-graf` *(optional `caveman`/`cavedeep`)* | Skip `memory-graf` if `< 25` code files (per `detect-skills` `signals`); skip `caveman`/`cavedeep` unless user wants compressed output. |
| `implement` | `code-model-router` *(explicit opt-in)*, `frontend-design` + `modern-web-design-guidelines`, `uli` | Skip `frontend-design`/`modern-web-design-guidelines` if `web_files == 0`; skip `uli` if no `install.sh`/Linux CLI installer; skip `code-model-router` for single small files (`< ~40` lines). |
| `verify` | `docker-test-lab`, `web-design-guidelines`, `security-audit` / `deep-security-audit` | Skip `docker-test-lab` if no `install.sh`/Docker/Linux runtime target; skip `web-design-guidelines` if `web_files == 0`; use `security-audit` for `feature`, `deep-security-audit` for `full`/`release`. |
| `release` | `repo-flow` + refresh `memory` / `memory-graf` | Skip `memory-graf` refresh if no `graphify-out/graph.json`. |

## 3. Human Approval Gates

1. **Gate 1 (`design -> implement`)**:
   - Summarize architecture, scope, and test plan; set `design=awaiting_approval` until user approves.
   - Only pass `--approve-gate` to `flow_ctl.py set-phase --phase implement --status in_progress --approve-gate` after explicit approval (and `unlock-code` if `strict-code` is locked).
2. **Gate 2 (`verify -> release`)**:
   - Present test results, audit summary, and pending items; set `verify=awaiting_approval` until user approves release.
   - Only pass `--approve-gate` to `set-phase --phase release --status in_progress --approve-gate` after user confirms `repo-flow` merge/tag/push.

