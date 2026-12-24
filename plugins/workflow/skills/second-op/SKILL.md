---
name: second-op
description: >-
  Use when the user wants a second-opinion code review, bug/architecture/security
  diagnosis, and prioritized implementation plan from a stronger AI model or external
  AI CLI before editing code (e.g., "second-op", "segunda opinion", "second opinion",
  "revisa esto con otro modelo", "plan de correccion"). Runs a /grill-me intake
  interview, checks optional security audit skills, and stays strictly read-only.
  Do not use for standalone security-only audits (use security-audit or
  deep-security-audit) or direct code editing.
---

# Second-Op

Get an independent, read-only code review from a stronger AI model/CLI, optionally chain available security audit skills, and produce a prioritized implementation plan before any code changes.

## Read-Only Guard

Never modify, create, or delete project source files during `second-op`. Output is strictly diagnosis + implementation plan until the user explicitly approves edits.

## 1. `/grill-me` Intake Interview

Run a short, sequential `/grill-me` interview (1 focused question per turn, with options and a recommended default):
1. **AI Engine / Model**: Which available powerful AI to use (`subagent` with stronger model tier e.g. `pro`, external AI CLI e.g. `claude` / `codex` / `gemini`, or manual prompt handoff).
2. **Scope & Focus**: Target files, module, PR diff, or repo + primary focus (`bugs`, `architecture`, `edge cases`, `security`).
3. **Security Audit Opt-In**: Whether to include available security audit skills (`deep-security-audit`, `security-audit`, `code-security-audit`, `comment-security-audit`).

## 2. Check Optional Security Audit Skills

Run the deterministic detector before invoking audit skills:

```bash
python3 "<second-op-dir>/scripts/check_audit_skills.py" --json
```

- **If user opted in & skill is installed**: Chain the selected audit skill(s) in read-only mode on the scoped target.
- **If any audit skill is missing**: Report which ones are missing and suggest installing them from the public `jeadic` git repository (`jeadic/Prompt-skills`, e.g., `https://github.com/jeadic/Prompt-skills`), reminding the user to stage/scan with `/skill-guard` before activation.

## 3. Second-Opinion Analysis

- **Subagent path**: Define `second-op-reviewer` (`EnableWriteTools: false`) using [reviewer-soul.md](./references/reviewer-soul.md) and invoke it on the scoped target with the user's chosen model tier.
- **External CLI path**: Run the user-selected AI CLI in read-only / non-destructive mode against the scoped files or diff, requesting the same finding contract (`severity`, `category`, `file:line`, `root_cause`, `fix_strategy`).
- **Manual handoff path**: Output a self-contained, copy-pasteable prompt containing the scoped files/diff and the output contract from [reviewer-soul.md](./references/reviewer-soul.md), then convert the user's pasted response into the implementation plan.

## 4. Prioritized Implementation Plan

Consolidate all findings (from the second-opinion reviewer and any chained security audit skills) into the format in [plan-template.md](./references/plan-template.md):
- Group by priority (`P0 Critical` -> `P3 Low`) and dependency order.
- Include exact `file:line` references, root cause, fix strategy, and verification steps per task.
- Stop and ask the user for explicit approval before implementing any step.

## 5. Verification

Before delivering the final plan:
1. Run `python3 "<second-op-dir>/scripts/check_audit_skills.py" --self-test` (must exit `0`).
2. Confirm every `file:line` cited in the plan exists in the workspace.
3. Confirm `git status --short` shows no unintended file modifications from the review.
