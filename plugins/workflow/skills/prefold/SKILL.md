---
name: prefold
description: >-
  Use when creating, choosing, or anchoring a dedicated project folder/working
  directory before coding or running other workflows (e.g., "prefold",
  "prepara carpeta", "crea directorio de proyecto", "new project folder"). Runs
  a short interview to set base path, safe folder name, and optional follow-up
  skills.
---

# Prefold

Provision and anchor a clean project working directory (`<base_path>/<project_name>`) before writing code or chaining follow-up skills.

## Workflow

1. **Pre-scan silently (explore before asking)**:
   - Check the active workspace (if any) and existing candidate base directories (`~/Projects`, `~/Dev`, `~/Code`, `~/src`, `~/Workspace`, and the environment's default scratch folder) without mutating anything.
2. **Run a `grill-me` interview (1 compact turn, max 3 questions)**:
   Read/apply `grill-me` principles and present numbered options with a `[Recommended]` default (or the runtime's question UI if available) to resolve:
   - **Base path**: offer detected existing candidate paths, the environment default scratch dir (`[Recommended]` when no dev folder exists), or a custom path.
   - **Project folder name**: validate safe relative folder name (reject `..`, `/`, `\`, `:`, null/control chars, leading/trailing whitespace, or empty); recommend `kebab-case` if input contains spaces/uppercase, while allowing valid custom names.
   - **Follow-up skill(s) to chain**: e.g., `repo-flow` (initialize git, `DEV_LOG.md`, branches), `uli`, `frontend-design`, `grill-me` (for app architecture), or `None` (`[Recommended]` when only folder setup was requested).
3. **Collision & safety check**:
   - If `<base_path>/<project_name>` does not exist: ready to create.
   - If it exists and is empty: confirm reuse.
   - If it exists and is **non-empty**: stop and offer `[1] Pick another name`, `[2] Reuse existing folder without deleting/overwriting anything`, or `[3] Cancel`. Never overwrite or delete files.
4. **Provision, anchor & chain**:
   - Create `<base_path>/<project_name>` (`mkdir -p`).
   - Anchor all subsequent file paths and shell commands to `<base_path>/<project_name>` for the rest of the session.
   - If the IDE/runtime has no active workspace (or points elsewhere), explicitly advise the user to set `<base_path>/<project_name>` as the active workspace.
   - If follow-up skill(s) were selected, read their `SKILL.md` and execute them immediately inside `<base_path>/<project_name>`.
5. **Verification**:
   - Verify `[ -d "<base_path>/<project_name>" ] && [ -w "<base_path>/<project_name>" ]`.
   - Report the absolute anchored path, workspace reminder (if needed), and chained skill outcome (or ready status).
