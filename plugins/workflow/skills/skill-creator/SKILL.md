---
name: skill-creator
description: >-
  Use when designing, writing, refactoring, or auditing an agent skill (SKILL.md,
  scripts, references) so it triggers reliably and stays token-efficient.
---

# Skill Creator

Build modular, token-efficient skills following the Agent Skills / Antigravity standard.

## Directory Layout

```text
skills/<skill-name>/
├── SKILL.md          # Required: YAML frontmatter + concise instructions
├── scripts/          # Optional: deterministic helper scripts
├── references/       # Optional: deep docs loaded only when needed
├── examples/         # Optional: sample inputs/outputs
└── resources/        # Optional: templates or static assets
```

## Authoring Rules

1. **Frontmatter (`name`, `description`)**:
   - `name`: lowercase, hyphenated, exact match to directory name.
   - `description`: 1-3 sentences in third-person ("Use when...") specifying **when** to trigger (keywords, tasks, file types) and **what** it does. This is the sole discovery signal before loading.
2. **Progressive Disclosure & Token Budget**:
   - Keep `SKILL.md` short (ideally < 80-120 lines) and procedural.
   - Move large reference tables, schemas, or specs into `references/` and link via relative paths.
   - Encapsulate fragile multi-step shell commands into `scripts/`.
3. **Zero Generic Filler**: Do not re-explain general coding hygiene the model already knows; capture only domain-specific rules, edge cases, and verification steps.
4. **Mandatory Verification Step**: Every skill must specify how the agent validates its output before finishing.

## Pre-Ship Checklist

- Valid YAML frontmatter (`name` == folder name, sharp `description`).
- No hardcoded secrets, absolute user-specific paths, or broken relative links.
- Tested against 2-3 realistic user prompts (should trigger + should NOT false-trigger).

