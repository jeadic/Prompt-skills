---
name: find-skills
description: >-
  Use when the user asks to discover, search, evaluate, or install agent skills
  for a capability, framework, or workflow (e.g., "find a skill for X", "is there
  a skill for Y", "npx skills").
---

# Find Skills

Locate, vet, and install reusable agent skills before reinventing workflows.

## Search Order

1. **Installed / local**: Check active workspace `.agents/skills/`, global `~/.gemini/config/skills/`, and installed plugins.
2. **Antigravity Marketplace**: Use `search_marketplace` for plugins and skills matching the capability or product.
3. **Open Skills Registry (`skills.sh` / GitHub)**:
   - Run `npx skills find <query>` (when Node/npx is available) or search `skills.sh` / GitHub (`SKILL.md`).
   - Inspect repo contents before recommending or installing.

## Evaluation Criteria

- **Fit**: Clear trigger `description`, concise instructions, no bloat.
- **Safety**: Audit any `scripts/` or shell commands for unexpected network calls, credential access, or destructive defaults.
- **Portability**: Prefer standard `SKILL.md` + optional `scripts/`/`references/` compatible with `~/.gemini/config/skills.json` or `.agents/skills/`.

## Output

Return top 1-3 options with:
1. Name + source/install command (`npx skills add <owner/repo>` or Marketplace card).
2. What it covers + any runtime dependencies.
3. Recommendation on whether to install as-is or adapt into a custom `SKILL.md`.

