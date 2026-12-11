---
name: deep-security-audit
description: >-
  Use when conducting a comprehensive end-to-end security hardening audit,
  secret-leak hunt (including Git/Forgejo commit history, browser-exposed
  VITE_/NEXT_PUBLIC_ keys, and exposed .env/.git/.map/backup files), dependency
  security-focused dependency and unused-package hygiene review, active protection
  testing (auth/RBAC bypass, XSS, SQLi, CSRF, CORS, security headers, rate limits,
  upload limits, expiring recovery links), and a formal Findings & Remediation
  Report. Do not use for quick comments-only triage (use comment-security-audit)
  or fast static code/infra scans without hardening verification (use
  code-security-audit or security-audit).
---

# Deep Security Audit

Full-spectrum security hardening, leak hunting, protection verification, and formal reporting across auth, browser/edge, server/DB, and supply chain.

## Guardrails

- **Never print raw secrets**: Always mask exposed tokens, passwords, and keys (`ab****yz`), even from Git/Forgejo history.
- **Read-only until approved**: Phases 1–3 are strictly read-only. Never edit code or run mutating fixes until the user confirms (respect `strict-code` / `tan` if active).

## Phase 1 — Boundary Mapping & Deterministic Scan

1. **Trace attack surface** *(soft integration)*: If `graphify-out/graph.json` exists (`memory-graf`), query auth/admin routes, upload handlers, and DB callers first instead of reading the whole repo.
2. **Run pre-scanner** (`py -3` on Windows if `python3` is a stub):
   `python3 "<skill-dir>/scripts/deep_scan.py" "<target_path>" --git-history --json`

## Phase 2 — Parallel Read-Only Subagent Audit

Read each `*-soul.md` below, register all 4 subagents via `define_subagent` (`EnableWriteTools: false`, `EnableMCPTools: false`, `EnableSubagentTools: false`), and call `invoke_subagent` in parallel in the **same turn** (passing `<target_path>`, `deep_scan.py` output, and [hardening-checklist.md](./references/hardening-checklist.md)); then stop calling tools and wait for completion notifications (do not poll):
- **`auth-access-auditor`** ([auth-access-soul.md](./references/auth-access-soul.md)): Auth, Argon2id/bcrypt, admin RBAC, rate limits, expiring reset links, suspicious-activity logging.
- **`client-edge-auditor`** ([client-edge-soul.md](./references/client-edge-soul.md)): Browser API-key removal, HTTPS/HSTS, cookies (`HttpOnly`/`Secure`/`SameSite`), CSRF, CORS, XSS, security headers/CSP.
- **`server-db-auditor`** ([server-db-soul.md](./references/server-db-soul.md)): Server-side validation, parameterized queries, DB TLS/isolation, upload type/size limits, debug off in prod, `.env` hygiene.
- **`supply-leak-auditor`** ([supply-leak-soul.md](./references/supply-leak-soul.md)): Vulnerable/unused dependencies, exposed files (`.env`/`.git`/`.map`/backups), Git/Forgejo history leaks, key revocation plan.

*(Fallback if subagent tools are unavailable: audit all 4 checklist sections sequentially in read-only mode.)*

## Phase 3 — Consolidate & Report

Merge and deduplicate hits across all 4 auditors (`CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW`) and present the **Findings & Remediation Report** using [verification-and-report.md](./references/verification-and-report.md). If any live secret was found in Git/Forgejo history or frontend bundles, elevate to `CRITICAL` with **revoke & rotate first**.

## Phase 4 — Gated Hardening & Active Protection Verification

1. **Wait for explicit approval** (and `unlock-code` if `strict-code` is active) before applying fixes or adding security tests.
2. After fixes, run the active verification suite in [verification-and-report.md](./references/verification-and-report.md):
   - Re-run `deep_scan.py "<target_path>" --git-history` (0 unresolved `CRITICAL`/`HIGH`).
   - Re-run dependency & unused-package audits (`npm audit`/`pip-audit`/`knip`/`vulture`).
   - Execute negative tests (auth/admin 401/403, SQLi/XSS, CSRF 403, CORS, headers, rate limit 429, upload reject, expired recovery token, debug/exposed paths).
   - Update the report with `VERIFIED` / `OPEN` status and observed test evidence.

