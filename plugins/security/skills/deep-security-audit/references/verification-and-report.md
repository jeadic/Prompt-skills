# Active Verification & Remediation Report Contract

## 1. Secret Leak Response Order (When Active Key Found)

1. **Revoke & rotate FIRST** on the provider/Forgejo/DB/cloud console (deleting a line in a new commit does not remove Git history).
2. Audit provider access logs for unauthorized usage during the exposure window.
3. Scrub Git history (`git filter-repo --invert-paths` / `--replace-text`) and force-push / clean caches/mirrors if required.
4. Confirm zero remaining hits via `deep_scan.py <target> --git-history`.

## 2. Active Protection Verification Suite

After applying approved fixes (with user confirmation and unlocked code mode), run **real negative tests** tailored to the stack (e.g., `pytest` / FastAPI `TestClient`, Vitest/Supertest, `curl` against local staging):

| Control | Negative Verification Check | Expected Result |
|---|---|---|
| Auth & Admin RBAC | Call protected & admin routes without token / with non-admin user | `401` / `403`, zero data leak |
| Password hashing | Inspect stored/created hash format in test | Argon2id / bcrypt (`>= 12`) / scrypt / PBKDF2 (`>= 600k`) |
| Recovery links | Reuse used token or submit expired token (`exp < now`) | Rejected (`400`/`401`/`410`), single-use enforced |
| Rate limiting | Burst login/reset/API calls past threshold | `429 Too Many Requests` + `Retry-After` |
| SQLi / XSS | Submit `' OR 1=1--`, `$ne`, `<script>alert(1)</script>` | Parameterized / rejected or escaped, no execution |
| Server validation | Submit malformed/oversized/extra fields bypassing UI | `400`/`422` validation error |
| CORS & Headers | Send disallowed `Origin` + inspect response headers | No `*` + credentials; CSP, HSTS, `nosniff`, `frame-ancestors` present |
| Cookies & CSRF | Inspect `Set-Cookie` + mutate with session cookie and no CSRF token | `HttpOnly; Secure; SameSite`; mutation rejected (`403`) |
| File uploads | Upload `.php`/`.exe`/polyglot or `> max_size` | Rejected (`400`/`413`/`415`), stored outside webroot |
| Debug & Exposure | Request `/nonexistent`, `/.env`, `/.git/config`, `/assets/*.map` | No stacktrace/debugger; `404`/`403` on sensitive paths |
| Deps & Scanner | Re-run `deep_scan.py --git-history` + `npm audit`/`pip-audit` | Zero unresolved `CRITICAL`/`HIGH` findings |

## 3. Formal Findings & Remediation Report Template

Present the final report in this structure (mask all secrets as `ab****yz`):

```markdown
# Deep Security Audit & Hardening Report
- **Target**: `<project>` | **Date**: `YYYY-MM-DD` | **Scope**: Code, Config, Dependencies, Git History, Protection Tests

## Summary
- Critical: N | High: N | Medium: N | Low: N | Verified Controls: X/Y

## Findings & Fixes
| ID | Severity | Area | Location | Issue | Fix Applied / Recommended | Verification Status |
|---|---|---|---|---|---|---|
| SEC-01 | CRITICAL | ... | `file:line` | ... | ... | `VERIFIED` / `PENDING` / `OPEN` |

## Compromised Secrets & Rotation Actions (if any)
- `[SEC-XX]` `<key-type>` (`ab****yz`) in `<commit/file>` -> **Revoke & rotate immediately**, then scrub history.

## Dependencies & Unused Packages
- Vulnerable packages updated / remaining advisories.
- Unused packages removed / flagged.

## Protection Test Evidence
- Exact commands executed + observed pass/fail counts (no extrapolated claims).
```

