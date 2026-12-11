---
name: security-audit
description: >-
  Use when running a fast read-only security audit across code, cryptography,
  databases, infrastructure configs, and comments/diffs simultaneously. Orchestrates
  three specialized read-only subagents in parallel in the background and
  consolidates one deduplicated report. For full web/auth hardening, browser key
  leaks, Git history scans, dependency hygiene, and active protection tests, use
  deep-security-audit instead.
---

# Security Audit (Parallel Multi-Agent Orchestrator)

Run a complete, non-blocking security audit by launching three specialized read-only subagents in parallel in the background and merging their outputs.

## Specialized Subagents (All `EnableWriteTools: false`)

1. **`appsec-crypto-auditor`** — soul: [appsec-crypto-soul.md](../code-security-audit/references/appsec-crypto-soul.md)
   - Scope: KDFs, encryption, key management, CSPRNG, auth/RBAC, SSRF, command injection, deserialization, CORS/cookies/TLS.
   - Scanner: `python "<code-security-audit-dir>/scripts/scan_code_security.py" <target_path>` + sections 1 & 3 of [checklist.md](../code-security-audit/references/checklist.md).
2. **`db-infra-auditor`** — soul: [db-infra-soul.md](../code-security-audit/references/db-infra-soul.md)
   - Scope: SQL/NoSQL injection, Redis/SQLite, DB TLS, least-privilege roles, Docker/Compose port exposure, `.env` & migrations.
   - Scanner: `python "<code-security-audit-dir>/scripts/scan_code_security.py" <target_path>` + section 2 of [checklist.md](../code-security-audit/references/checklist.md).
3. **`comment-sec-auditor`** — soul: [comment-sec-soul.md](../comment-security-audit/references/comment-sec-soul.md)
   - Scope: comments, docstrings, TODO/FIXME, HTML comments, git diffs (`--staged`/`--diff`), false-positive triage.
   - Scanner: `python "<comment-security-audit-dir>/scripts/scan_comments.py" <target_path>`.

*(If sibling skill directories are not mounted, keep the exact same 3 role scopes, read-only rules, and masked output contracts inline.)*

## Orchestration Workflow

1. **Define all 3 subagents** via `define_subagent` (`EnableWriteTools: false`, `EnableMCPTools: false`, `EnableSubagentTools: false`).
2. **Fan out in parallel**: Call `invoke_subagent` for all 3 roles in the **same turn**, passing `<target_path>` (or `--staged`/`--diff` scope) and exact script/checklist paths. Stop calling tools and wait for all 3 completion messages.
   - If the target has zero DB/Docker/infra/env files, you may omit `db-infra-auditor` and note it in the final summary.
   - For narrow requests (code-only or comments-only), use `/code-security-audit` or `/comment-security-audit` separately instead.
3. **Consolidate & Deduplicate**:
   - Merge all subagent reports into one summary sorted `CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW`.
   - Deduplicate identical `file:line` findings (e.g., secret in a comment flagged by both `scan_code_security.py` and `scan_comments.py`): keep highest severity and combine recommended actions.
   - **Never print full secrets** — enforce `ab****yz` masking across the entire merged report.
   - Wait for explicit user confirmation before applying fixes (respect `strict-code` if active).
4. **Verify after fixes**:
   - Re-run both `scan_code_security.py` and `scan_comments.py` on `<target_path>` plus project tests; confirm zero remaining `CRITICAL`/`HIGH` findings.
