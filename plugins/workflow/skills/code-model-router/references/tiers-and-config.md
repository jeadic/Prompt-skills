# Capability Tiers & Project Overrides

Define work by abstract capability tier rather than hardcoded vendor model versions so workflows stay portable across clients and model releases.

## Default Tier Mapping

| Tier | Responsibility | Antigravity (`invoke_subagent`) | Claude Code (`Agent`) |
|---|---|---|---|
| **T1 · Heavy** | Architecture, file layout, interfaces/types, invariants, complex multi-file debugging | `pro` *(or `inherit` if coordinator already runs on a strong model)* | `opus` |
| **T2 · Fast** | Bounded module implementation, refactors from T1 contracts, unit tests | `flash` | `sonnet` |
| **T3 · Lite** | Boilerplate, docstrings, simple renames, log/test-output triage, formatting | `flash_lite` | `haiku` |

## When NOT to Split

Skip tier delegation and execute directly in the current session when:
- Estimated change is `< ~40` lines in a single straightforward file (subagent cold-start context costs more tokens than direct execution).
- Current task is exploratory Q&A or a simple lookup.

## Optional Project Overrides

### 1. `.agents/model-router.json`

```json
{
  "mode": "auto",
  "tiers": {
    "T1": { "antigravity": "pro", "claude": "opus" },
    "T2": { "antigravity": "flash", "claude": "sonnet" },
    "T3": { "antigravity": "flash_lite", "claude": "haiku" }
  }
}
```

- `mode`: `"auto"` (Mode A when subagent `Model` exists, else Mode B), `"subagent"`, or `"handoff"`.

### 2. `.agents/memory.md` One-Line Override

If `memory` is active and no JSON config exists, one dated note under `## Preferences` is recognized by `router_ctl.py config`:

```markdown
- `YYYY-MM-DD`: `code-model-router`: mode=subagent, T2=flash, T3=flash_lite.
```

