---
name: skill-creator
description: >-
  Use when designing, writing, refactoring, or auditing an agent skill (SKILL.md,
  scripts, references) so it triggers reliably and stays token-efficient.
  Delegates architecture and quality/trigger auditing to specialized read-only
  subagents.
---

# Skill Creator

Build and audit modular, token-efficient skills following the Agent Skills / Antigravity standard using specialized read-only subagents.

## Directory Layout

```text
skills/<skill-name>/
├── SKILL.md          # Required: YAML frontmatter + concise instructions (< 120 lines)
├── scripts/          # Optional: deterministic helper scripts
├── references/       # Optional: deep docs or subagent *-soul.md files
├── examples/         # Optional: sample inputs/outputs
└── resources/        # Optional: templates or static assets
```

## Specialized Subagents (All `EnableWriteTools: false`)

- **`skill-architect`** ([skill-architect-soul.md](./references/skill-architect-soul.md)): designs folder layout, sharp `name`/`description`, progressive disclosure split, optional subagent roles, and a 5-prompt trigger suite.
- **`skill-auditor`** ([skill-auditor-soul.md](./references/skill-auditor-soul.md)): runs [validate_skill.py](./scripts/validate_skill.py) and evaluates trigger precision, token budget, generic filler, and link/path portability.

## Workflows

### A. Create or Refactor a Skill
1. **Design** *(skip only for trivial 1-line edits)*: read [skill-architect-soul.md](./references/skill-architect-soul.md), define `skill-architect` via `define_subagent` (`EnableWriteTools: false`), and invoke it in background to get the layout + trigger suite.
2. **Author** *(respect `strict-code` if active)*: write `SKILL.md`, `references/`, and `scripts/` following the approved blueprint with zero generic filler and a mandatory verification step.
3. **Audit & Verify**: define + invoke `skill-auditor` in background (pointing it to `<skill-dir>` and `<skill-creator-dir>/scripts/validate_skill.py`), and fix any `FAIL` or broken links before finishing.

### B. Audit Existing Skills (Parallel)
- For multiple skills, define `skill-auditor` once and call `invoke_subagent` in parallel (1 per skill or category) in the same turn; stop calling tools and wait for notifications.
- *Fallback (if subagents unavailable)*: run `python "<skill-creator-dir>/scripts/validate_skill.py" <skill_dir>` and evaluate frontmatter, line budget (< 120), links, and 3 positive + 2 negative trigger prompts directly.
