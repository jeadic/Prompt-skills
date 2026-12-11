# Memory Graf: Commands and Modes

Reference for [memory_graf_ctl.py](../scripts/memory_graf_ctl.py) and underlying `graphifyy` lookups.

## Runner Installation (One-Time per Machine)

`graphifyy` requires Python `3.11.5–3.14`:

```bash
uv tool install graphifyy     # recommended
# or: pipx install graphifyy
# Windows fallback: py -3 -m pip install graphifyy
```

For optional semantic doc/media extras when explicitly requested: `graphifyy[pdf,office]`, `graphifyy[gemini]`.

## Terse Lookups (Lowest Token Cost — Prefer First)

All commands run read-only via:
`memory_graf_ctl.py lookup --root "<project_root>" <subcommand> [args...]`

| Subcommand | Example args | Returns |
|---|---|---|
| `def` | `verify_session` | Definition `file:line` |
| `callers` | `verify_session --depth 2` | Call sites (`rg`-verified) |
| `callees` | `AuthService.login` | Outbound calls from symbol |
| `chain` | `OrderController TaxCalculator` | Call path hop by hop |
| `importers` | `auth/session.py` | Files importing module |
| `tests` | `verify_session` | Test files exercising symbol |
| `outline` | `src/auth.py` | File symbols with line numbers |

## Graph Traversal & Architecture Lookups

Use only when terse `file:line` lookups are insufficient:

- `query "<question>" --budget 1500` — BFS scoped subgraph (`--dfs` for deep single path).
- `path "<nodeA>" "<nodeB>"` — Shortest graph path with edge confidence (`EXTRACTED`/`INFERRED`).
- `explain "<node>"` — Node summary, community, degree, and neighbors.
- `affected <file_or_symbol>` — Blast radius of a change.
- `god-nodes` — Highest-degree architectural hubs.
- `cycles` — Import cycles across modules.

## Build & Update Flags

- `build --root "<project_root>"`: Runs `graphify extract . --code-only` (0 LLM tokens, no HTML).
  - `--viz`: Also runs `graphify export html` to generate `graphify-out/graph.html`.
  - `--docs`: Opt-in semantic extraction for docs/PDFs/images (uses LLM tokens; pair with `--backend <name>` / `--model <id>` if needed).
  - `--no-cluster`: Skip community clustering on very large repos.
  - `--force`: Bypass incremental skip / shrink guard.
- `update --root "<project_root>"`: Runs `graphify update .` (incremental AST refresh, 0 LLM tokens). Supports `--force` and `--no-cluster`.

## Soft `memory` Integration Pointer

When `<project_root>/.agents/memory.md` exists, keep at most one telegraphic line under `## Stack & Commands`:

```markdown
- `YYYY-MM-DD`: Code graph in `graphify-out/` (AST-only); query via `memory-graf`, refresh with `update`.
```

