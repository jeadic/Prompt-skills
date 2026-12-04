---
name: comment-security-audit
description: >-
  Use when auditing source code comments, docstrings, TODO/FIXME notes, HTML
  comments, or git diffs for security leaks such as passwords, API tokens,
  private URLs, internal IPs/hosts, credentials, or risky operational notes.
---

# Comment Security Audit

Detect and triage secrets, internal infrastructure leaks, and dangerous operational notes hidden inside code comments.

## Workflow

1. **Run scanner script** (fast deterministic pass over comments only):
   ```bash
   python plugins/security/skills/comment-security-audit/scripts/scan_comments.py <target_path>
   ```
   Use `--staged` or `--diff` when auditing only pending git changes.
2. **Triage findings (eliminate false positives)**:
   - Inspect flagged lines in context (`file:line`).
   - Confirm whether a URL is truly sensitive (private admin panel, webhook, internal IP/domain, credentials in URL) vs benign public docs/license/example (`example.com`).
   - Check multi-line block comments (`/* ... */`, `<!-- ... -->`, `""" ... """`) around `HIGH` hits for adjacent leaked context.
3. **Report safely (NEVER echo full secrets)**:
   - Group findings by severity: `HIGH` (credentials, tokens, private keys, auth URLs) -> `MEDIUM` (internal hosts/IPs, bypass/disable-TLS/backdoor notes, debug creds) -> `LOW` (stale suspicious TODO/FIXME, public external URLs worth reviewing).
   - Always mask values (`ab****yz`) in the report.
   - Recommend concrete action per hit: remove comment, rotate exposed secret if committed to git history, or move non-secret config to env/docs.
4. **Verify**:
   - After fixes are applied, re-run `scan_comments.py <target_path>` and confirm zero unresolved `HIGH` findings.
