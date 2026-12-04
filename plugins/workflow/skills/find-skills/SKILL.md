---
name: find-skills
description: >-
  Use when the user asks to discover, search, evaluate, or install agent skills
  for a capability, framework, or workflow (e.g., "find a skill for X", "is there
  a skill for Y", "npx skills", or searching internal Forgejo repos).
---

# Find Skills

Locate, vet, and install reusable agent skills before reinventing workflows.

## Search Order

1. **Installed / local**: Check active workspace `.agents/skills/`, global `~/.gemini/config/skills/`, `~/.gemini/config/plugins.json`, and installed plugins.
2. **Private Forgejo** (user's own repos):
   - Run [search_forgejo.py](./scripts/search_forgejo.py) (resolving its path relative to this `SKILL.md`; uses `$FORGEJO_URL` or git `origin`, and `$FORGEJO_TOKEN` when auth is required):
     ```bash
     python "<skill-dir>/scripts/search_forgejo.py" "<query>"
     ```
   - If Forgejo returns 401/403 without `FORGEJO_TOKEN`, tell the user to set `FORGEJO_TOKEN` (or `git pull` their local clone) instead of bypassing auth.
3. **Antigravity Marketplace**: Use `search_marketplace` for plugins and skills matching the capability or product.
4. **Open Skills Registry (`skills.sh` / GitHub)**:
   - Run `npx skills find <query>` (when Node/npx is available) or search `skills.sh` / GitHub (`SKILL.md`).
   - Inspect repo contents before recommending or installing.

## Evaluation Criteria

- **Fit**: Clear trigger `description`, concise instructions, no bloat.
- **Safety**: Audit any `scripts/` or shell commands for unexpected network calls, credential access, or destructive defaults.
- **Portability**: Prefer standard `SKILL.md` + optional `scripts/`/`references/` compatible with `~/.gemini/config/skills.json` or `.agents/skills/`.

## Output

Return top 1-3 options with:
1. Name + source/install command (`git clone`, `npx skills add <owner/repo>`, or Marketplace card).
2. What it covers + any runtime dependencies.
3. Recommendation on whether to install as-is or adapt into `Prompt-skills`.
