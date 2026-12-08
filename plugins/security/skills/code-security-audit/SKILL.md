---
name: code-security-audit
description: >-
  Use when auditing source code, credential storage, database security,
  cryptography, or app configuration for vulnerabilities (plaintext secrets,
  weak hashing/encryption, SQL/NoSQL injection, broken auth, insecure DB/TLS/Docker
  defaults). Runs specialized AppSec/Crypto and DB/Infra subagents in parallel.
---

# Code Security Audit

Audit codebase, credential cryptography, database security, and runtime configs using specialized read-only subagents running in parallel in the background.

## Parallel Subagent Workflow

1. **Prepare specialized auditors** (read their soul files first):
   - `appsec-crypto-auditor`: [appsec-crypto-soul.md](./references/appsec-crypto-soul.md) + sections 1 & 3 of [checklist.md](./references/checklist.md).
   - `db-infra-auditor`: [db-infra-soul.md](./references/db-infra-soul.md) + section 2 of [checklist.md](./references/checklist.md).
   Define both with `define_subagent` (`EnableWriteTools: false`, `EnableMCPTools: false`, `EnableSubagentTools: false`).
2. **Launch in parallel (background)**:
   - Call `invoke_subagent` for both `appsec-crypto-auditor` and `db-infra-auditor` in the **same turn**, passing `<target_path>` (or `--staged`/`--diff` scope) and the exact path to `<skill-dir>/scripts/scan_code_security.py` and `<skill-dir>/references/checklist.md`.
   - Skip `db-infra-auditor` only when the target clearly contains no SQL/NoSQL, ORM, migrations, `.env`, Redis/SQLite, or Docker/Compose files.
   - Stop calling tools and wait for both subagent notifications (do not poll).
   - *Fallback (if subagent tools are unavailable)*: run `python "<skill-dir>/scripts/scan_code_security.py" <target_path>` directly and check both scopes against [checklist.md](./references/checklist.md).
3. **Consolidate & Report**:
   - Merge findings, deduplicate overlapping `file:line` hits (keep highest severity), and sort `CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW`.
   - **Never print full secrets** — mask values (`ab****yz`).
   - Wait for explicit user confirmation before applying any patch (respect `strict-code` if active).
4. **Verify after fixes**:
   - Re-run `python "<skill-dir>/scripts/scan_code_security.py" <target_path>` and existing project tests; confirm zero unresolved `CRITICAL`/`HIGH` findings.
