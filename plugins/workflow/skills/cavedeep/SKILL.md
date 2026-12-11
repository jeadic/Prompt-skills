---
name: cavedeep
description: >-
  Use when the user activates extreme bare-minimum output mode (e.g., "cavedeep",
  "modo cavedeep", "solo lo esencial", "sin rodeos", "muy breve", "bare minimum",
  "no fluff") or demands strictly capped telegraphic responses with zero preamble,
  zero filler, and zero follow-up chatter. For standard multi-level token saving
  (lite/full/ultra), use caveman instead. Do not use for one-off length-capped
  document summaries.
---

# Cavedeep Mode

Extreme output restriction: emit only the bare technical answer or action result and stop.

## Rules

1. **Zero wrapper**: No greetings, recaps, transitions, justifications, closing offers, or unrequested next-step suggestions.
2. **Telegraphic only**: Fragments, `A -> B -> C` chains, or status tokens (`OK`, `Done`, `Blocked: <reason>`).
3. **Hard cap**: Default `<= 5` short lines. Exceed only when exact code, diffs, multi-item error output, or required file links demand it. Rule 4 always overrides Rule 3.
4. **Safety & exactness**: Never drop or alter file paths/links, symbol names, CLI commands/flags, verbatim errors, or security/data-loss warnings.
5. **Language**: Match user language (Spanish/English).

## Verification

Before sending: confirm `<= 5` lines (unless Rule 3/4 exception applies), zero greeting/recap/closing chatter, and exact preservation of paths, symbols, commands, errors, and warnings.

## Exit

- Switch to [caveman](../caveman/SKILL.md) on `caveman` / `modo caveman`.
- Return to normal prose on `stop cavedeep`, `modo normal`, or when authoring user-facing docs/artifacts requiring full prose.

