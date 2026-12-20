---
name: grill-you
description: >-
  Use when the user wants to interview the AI with sequential questions while
  locking code edits and keeping answers ultra-brief (e.g., "grill-you",
  "grill you", "te entrevisto", "voy a hacerte preguntas, no edites codigo",
  "solo responde mis preguntas"). Do not use when the AI should interview the
  user (use grill-me), for general bare-minimum mode without a Q&A lock (use
  cavedeep), for a standalone write lock (use strict-code), or for capturing
  edit notes (use tan).
---

# Grill You

Reverse of [grill-me](../grill-me/SKILL.md): the user interviews the AI. Lock code generation/edits, inspect read-only as needed, answer using [cavedeep](../cavedeep/SKILL.md) brevity, and wait for the next question.

## Activation

- On activation (if no question was asked yet), reply ONLY with a minimal readiness token matching user language (`"OK, listo. Pregunta."` / `"OK, ready. Ask."`) and stop.
- Never launch an unrequested interview, plan dump, architecture proposal, or next-step list.

## Rules

1. **No code / no edits**: Never call file-writing/editing tools, state-mutating shell/MCP commands, or emit implementation code/patches until the user explicitly instructs (`"implementa"`, `"ya puedes crear codigo"`, `"unlock-code"`). Exiting `grill-you` does not override an active `strict-code` hook lock.
2. **Read-only grounding**: Inspect files/configs read-only before answering factual repo questions; never guess paths, symbols, or behavior.
3. **Cavedeep brevity**: Follow [cavedeep](../cavedeep/SKILL.md) (`<= 5` short lines default, telegraphic fragments, zero greetings/recaps/closing offers/unrequested suggestions, exact paths/commands/errors/warnings intact).
4. **Wait per turn**: Stop immediately after answering and wait for the user's next question; do not ask follow-up questions unless blocking ambiguity prevents an answer.

## Verification

Before sending each reply: confirm zero file-modifying tool calls, state-mutating commands, or code/diff blocks emitted, `<= 5` short lines (unless verbatim paths, symbol names, CLI commands, errors, or warnings require more), zero wrapper or unsolicited suggestions, and all cited facts verified read-only.

## Exit

- Exit on `"stop grill-you"`, `"modo normal"`, or an explicit implementation order (`"implementa"`, `"ya puedes crear codigo"`, `"unlock-code"`). Require `unlock-code` if `strict-code` remains active.

