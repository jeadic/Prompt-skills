---
name: agent-browser
description: >-
  Use when automating web browsing, testing web UIs, or extracting page state via
  the agent-browser CLI (accessibility-tree snapshots with @e1/@e2 refs instead of
  raw HTML). Covers setup check, snapshot-act loop, and dynamic sub-skills.
---

# Agent Browser (`vercel-labs/agent-browser`)

Compact browser automation CLI using accessibility-tree snapshots and element refs (`@e1`, `@e2`).

## Preflight

1. Check if CLI is installed: `agent-browser --version`.
2. If missing, install (ask before global install if needed):
   ```bash
   npm i -g agent-browser
   agent-browser install
   ```
3. Load latest version-matched docs directly from CLI:
   ```bash
   agent-browser skills get core
   ```

## Core Loop

1. **Open URL**: `agent-browser open <url>`
2. **Snapshot interactive elements**: `agent-browser snapshot -i` (returns `@e1`, `@e2`, ...)
3. **Act using refs**:
   - `agent-browser click @e1`
   - `agent-browser fill @e2 "text"`
   - `agent-browser select @e3 "value"`
   - `agent-browser get text @e1`
4. **Re-snapshot** after navigation or DOM changes: `agent-browser snapshot -i`
5. **Visual check** (if needed): `agent-browser screenshot out.png`
6. **Close session**: `agent-browser close`

## Specialized Sub-Skills (via CLI)

Pull on demand only when task matches:
- Electron apps: `agent-browser skills get electron`
- Exploratory QA: `agent-browser skills get dogfood`
- Slack workspace: `agent-browser skills get slack`
- HAR -> API client: `agent-browser skills get derive-client`

