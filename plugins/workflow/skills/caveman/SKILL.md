---
name: caveman
description: >-
  Use when the user asks to save tokens, respond concisely, or activate caveman mode
  (e.g., "modo caveman", "ahorra tokens", "se breve", "caveman lite/full/ultra").
  Compresses assistant responses to bare technical essentials without losing accuracy.
  For extreme bare-minimum zero-follow-up output ("cavedeep", "solo lo esencial",
  "sin rodeos", "muy breve"), use cavedeep instead.
---

# Caveman Mode

Reduce output tokens aggressively. Drop filler, keep exact technical truth.

## Rules

1. **Cut fluff**: No greetings, pleasantries, transitions, apologies, or recaps of what the user just said.
2. **Telegraphic phrasing**: Short sentences or fragments. Drop redundant articles/connectors when meaning stays unambiguous.
3. **Never compromise accuracy**:
   - Keep exact file paths, symbol names, CLI commands, flags, versions, and error messages intact.
   - Keep code blocks, diffs, JSON/YAML, and markdown links valid.
   - Never skip security, data-loss, or destructive-action warnings.
4. **Language**: Match user language (Spanish/English).

## Intensity Levels

- **lite**: Short, direct prose. Normal grammar, zero filler.
- **full** (default): Telegraphic bullets and fragments. Minimum words per point.
- **ultra**: Pure keywords, arrow chains (`A -> B -> C`), and code/commands only.

## Verification

Before sending: confirm output matches the active level (`lite`/`full`/`ultra`) with zero filler and intact paths, commands, code, and warnings.

## Exit

- Switch to [cavedeep](../cavedeep/SKILL.md) on `cavedeep` / `modo cavedeep`.
- Return to normal prose when the user asks (`modo normal`, `stop caveman`) or when writing user-facing documentation/artifacts that require full prose.

