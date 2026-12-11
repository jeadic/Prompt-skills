# State Schema & Graceful Fallbacks

## 1. `.agents/project-flow.json` Schema

Managed strictly through [flow_ctl.py](../scripts/flow_ctl.py):

```json
{
  "schema_version": 1,
  "profile": "full",
  "current_phase": "design",
  "gates": {
    "design_to_implement": false,
    "verify_to_release": false
  },
  "signals": {
    "has_git": true,
    "has_dev_log": false,
    "has_memory": false,
    "has_graph": false,
    "has_installer": false,
    "has_docker": false,
    "code_files": 42,
    "web_files": 8,
    "suggest_skip": { "prefold": true, "memory-graf": false }
  },
  "phases": {
    "init": { "status": "completed", "note": "" },
    "design": { "status": "in_progress", "note": "" },
    "context": { "status": "pending", "note": "" },
    "implement": { "status": "pending", "note": "" },
    "verify": { "status": "pending", "note": "" },
    "release": { "status": "pending", "note": "" }
  },
  "created_at": "2026-12-11T22:00:00Z",
  "updated_at": "2026-12-11T22:05:00Z"
}
```

## 2. Graceful Fallbacks When Optional Skills Are `MISSING`

`flow_ctl.py detect-skills` never aborts when an optional skill is absent. Report missing optional skills once and apply the minimal fallback:

- **`prefold` missing**: Confirm `<project_root>` path and create directory safely without overwriting existing files.
- **`repo-flow` missing**: Keep commits clean, update `CHANGELOG.md` if present, and never force-push or merge without user OK.
- **`grill-me` missing**: Ask 2-3 focused questions with numbered options + `[Recommended]` default before coding.
- **`memory` / `memory-graf` missing**: Read repo `README.md`/entry points directly and run `rg` for callers.
- **`frontend-design` / `modern-web-design-guidelines` / `web-design-guidelines` missing**: Check CSS/HTML contrast, keyboard a11y, `@supports` fallbacks, and responsive widths (`375px` / `1280px`).
- **`uli` / `docker-test-lab` missing**: Test locally with non-destructive dry-runs or report Linux container test gap.
- **`security-audit` / `deep-security-audit` missing**: Check secrets, parameterized queries, auth/RBAC, CORS/cookies/headers, and run native `npm audit`/`pip-audit` + tests.
- **Optional modifier skills (`strict-code`, `tan`, `caveman`, `cavedeep`, `code-model-router`) missing**: No-op; continue normally without blocking the pipeline.

