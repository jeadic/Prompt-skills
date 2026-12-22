---
name: skill-guard
description: >-
  Use whenever installing, cloning, downloading, copying, linking, auditing, or
  writing agent skills or plugins from a repository, URL, CLI (npx skills,
  git clone, install.py, agy plugin install), or local files into skill
  directories (.agents/skills, ~/.gemini/config, ~/.claude/skills,
  ~/.cursor/skills, ~/.codex/skills, ~/.codeium/windsurf/skills,
  ~/.config/opencode/skills). Scans SKILL.md, scripts/, hooks, and configs into
  Critical, Medium, and Low risk tiers, gating Critical installs on explicit
  user confirmation while allowing Medium and Low with warnings.
---

# Skill Guard

Always-on supply-chain guard for third-party skills and plugins. Intercepts installs before activation, runs deterministic + semantic checks, and enforces the 3-tier decision policy.

## Always-On Integration

- **Antigravity plugin mode**: `rules/AGENTS.md` + `hooks.json` (`SessionStart` + `PreToolUse`) stay active automatically whenever `plugins/skill-guard` is enabled.
- **Standalone / cross-agent mode**: Run the workflow below whenever installing, copying, or reviewing any external skill.

## Audit Workflow (Stage -> Scan -> Gate)

1. **Stage before activating**: Never clone or extract an untrusted repo directly into an active skill path (`~/.agents/skills/`, `.agents/skills/`, `~/.gemini/config/`, `~/.claude/skills/`, `~/.cursor/skills/`). Stage into a temporary folder (`mktemp -d`) first, or point directly at an already-local candidate folder.
2. **Run deterministic scanner**:
   ```bash
   python3 "<skill-dir>/scripts/scan_skill_risk.py" <staged_or_target_path> --json
   ```
   - Exit codes: `2` = `CRÍTICO`, `1` = `MEDIO` or `BAJO`, `0` = `NONE`.
3. **Optional deep triage** (when `MEDIO`/`CRÍTICO` hits look ambiguous or scripts look obfuscated):
   - Read [skill-risk-soul.md](./references/skill-risk-soul.md) and [risk-matrix.md](./references/risk-matrix.md).
   - Define `skill-risk-auditor` (`EnableWriteTools: false`, `EnableMCPTools: false`, `EnableSubagentTools: false`) and invoke it in background on `<staged_or_target_path>`.
4. **Apply 3-Tier Policy**:
   - **`CRÍTICO` (Block & Ask User)**: Do NOT install, link, or enable. Show `rule_id`, `file:line`, masked snippet (`ab****yz`), and impact, then ask the user explicitly whether to allow or abort. Delete staging dir if aborted.
   - **`MEDIO` (Allow + Prominent Warning)**: Complete installation, and output a clear `[MEDIO]` warning block listing every finding and mitigation.
   - **`BAJO` (Allow + Concise Warning)**: Complete installation, and append a brief `[BAJO]` notice summarizing minor findings.
   - **`NONE`**: Proceed normally.

## Verification

Before finalizing any installed skill:
- Confirm `scan_skill_risk.py` ran on the final installed directory and returned the expected exit code (`0` or `1`; or `2` only with explicit user approval).
- Confirm no symlinks resolve outside the installed skill root and clean up any temporary staging folder.
