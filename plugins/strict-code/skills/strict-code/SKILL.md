---
name: strict-code
description: >-
  Use when the user activates strict no-code mode (e.g., "strict-code",
  "estrict-code", "no crees codigo sin que te lo indique") or asks to unlock it
  ("unlock-code"). Prohibits creating, editing, or outputting implementation code
  until explicitly unlocked.
---

# Strict Code Mode

Enforce a hard, non-diluting lock against writing or generating code until the user unlocks it.

## Activation & Unlock

- **Activate**: `strict-code` / `estrict-code` (or `/strict-code`)
- **Unlock**: `unlock-code` (or `"ya puedes crear codigo"`, `"stop strict-code"`)

## Rules While Active

1. **No file writes or edits**: Never call `write_file`, `edit_file`, or file-modifying commands. (Antigravity's `PreToolUse` hook also blocks writes at the system level.)
2. **No implementation code in chat**: Do not output code patches, scripts, or implementation snippets unless the user asks for a purely conceptual example or unlocks code mode.
3. **Allowed actions**: Inspect/read files, search, ask clarifying questions (`grill-me`), and present architecture/plans.
4. **Stay locked across turns**: Never assume a follow-up question unlocks code mode; wait for `unlock-code` or explicit approval to write code.

