---
name: comment-security-audit
description: >-
  Use when auditing source code comments, docstrings, TODO/FIXME notes, HTML
  comments, or git diffs for security leaks such as passwords, API tokens,
  private URLs, internal IPs/hosts, credentials, or risky operational notes.
  Delegates triage to a dedicated read-only background subagent.
---

# Comment Security Audit

Detect and triage secrets, internal infrastructure leaks, and dangerous operational notes hidden inside code comments and git diffs via a specialized read-only background subagent.

## Subagent Workflow

1. **Define specialized auditor**:
   - Read [comment-sec-soul.md](./references/comment-sec-soul.md).
   - Register `comment-sec-auditor` via `define_subagent` (`EnableWriteTools: false`, `EnableMCPTools: false`, `EnableSubagentTools: false`).
2. **Launch in background**:
   - Invoke `comment-sec-auditor` via `invoke_subagent`, passing `<target_path>` (or `--staged`/`--diff` for pending git changes) and the exact path to [scan_comments.py](./scripts/scan_comments.py):
     `python "<skill-dir>/scripts/scan_comments.py" <target_path>`
   - Wait for completion notification (do not poll).
   - *Fallback (if subagent tools are unavailable)*: run `scan_comments.py` directly and triage hits in context (`file:line` + surrounding multi-line block comments `/* ... */`, `<!-- ... -->`, `""" ... """`).
3. **Report safely (NEVER echo full secrets)**:
   - Present triaged findings grouped by `HIGH` -> `MEDIUM` -> `LOW` with masked values (`ab****yz`) and concrete action (remove comment, rotate exposed secret if committed to git history, or move non-secret config to env/docs).
   - Wait for user confirmation before editing files (respect `strict-code` if active).
4. **Verify after fixes**:
   - Re-run `python "<skill-dir>/scripts/scan_comments.py" <target_path>` and confirm zero unresolved `HIGH` findings.
