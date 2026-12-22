# Skill Guard — Always-On Policy

Whenever a task installs, clones, downloads, copies, links, or writes an agent skill or plugin (`npx skills add`, `git clone`, URL download, `install.py`, `agy plugin install`, or writing into `.agents/skills/`, `~/.agents/skills/`, `~/.gemini/config/`, `~/.claude/skills/`, `~/.cursor/skills/`, `~/.codex/skills/`, `~/.codeium/windsurf/skills/`, `~/.config/opencode/skills/`), apply `/skill-guard` automatically before activation:

1. **Stage first:** Never clone or install an untrusted remote skill directly into an active skill directory. Stage into a temporary directory first (`mktemp -d`), then scan with `scan_skill_risk.py --json`.
2. **3-tier action gate:**
   - **`CRÍTICO`**: Do NOT install, link, or activate. Report findings (`rule_id`, `file:line`, masked snippet) and ask the user explicitly whether to allow or abort.
   - **`MEDIO`**: Allow installation, and emit a prominent `[MEDIO]` warning listing each finding and mitigation.
   - **`BAJO`**: Allow installation, and emit a concise `[BAJO]` notice summarizing minor findings.
3. **Clean up:** Delete temporary staging directories if the user aborts a `CRÍTICO` skill. Never bypass `strict-code` write locks.
