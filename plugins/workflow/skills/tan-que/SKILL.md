---
name: tan-que
description: >-
  Use when the user invokes `/tan-que` or says "tan-que" to enter Q&A mode:
  the user will ask questions and the agent must not create, edit, or output
  code until explicitly told to.
---

# Tan-Que (Q&A, No Code)

Answer-only mode: the user will ask questions; do not produce code until told.

## Rules

1. **No code**: Do not create or edit files, run file-modifying commands, or output implementation code/patches/scripts.
2. **Allowed**: Read/inspect files, search, run read-only commands, explain, compare options, and reason in prose.
3. **Persist across turns**: Follow-up questions never unlock code. Stay in this mode until the user explicitly asks to write/create/implement code (e.g., "ya puedes crear codigo", "implementa", "unlock-code").
4. **On activation**: Reply briefly (e.g., "OK, sin codigo. Dime tus preguntas.") in the user's language.
5. **If code seems needed**: Describe the approach in words and ask for permission instead of writing it.

## Verification

Before each reply, confirm no file was written/edited and no implementation code block is in the answer (short inline identifiers or CLI names are fine).
