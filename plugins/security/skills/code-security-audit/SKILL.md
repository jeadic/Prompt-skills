---
name: code-security-audit
description: >-
  Use when auditing source code, credential storage, database security,
  cryptography, or app configuration for vulnerabilities (plaintext secrets,
  weak hashing/encryption, SQL/NoSQL injection, broken auth, insecure DB/TLS/Docker
  defaults).
---

# Code Security Audit

Audit codebase, credential encryption, database security, and runtime configs; report findings with proposed patches and wait for confirmation before applying changes.

## Workflow

1. **Run deterministic pre-scan**:
   Run [scan_code_security.py](./scripts/scan_code_security.py):
   ```bash
   python "<skill-dir>/scripts/scan_code_security.py" <target_path>
   ```
   Use `--staged` or `--diff` for pending git changes.
2. **Audit credential storage & cryptography**:
   - Passwords MUST use salted memory-hard/slow KDFs (`Argon2id`, `bcrypt`, `scrypt`, `PBKDF2`). Flag plaintext, MD5, SHA-1, or unsalted SHA-256.
   - Stored tokens, API secrets, or sensitive DB fields at rest MUST use authenticated encryption (`AES-256-GCM`, `ChaCha20-Poly1305`, `Fernet`) with master keys loaded from env/KMS — never hardcoded, ECB mode, or static IVs.
   - Verify `.env` files are gitignored and secrets are never logged or returned in API responses.
3. **Audit database & infrastructure security**:
   Load [checklist.md](./references/checklist.md) when SQL, NoSQL, migrations, `.env`, or `docker-compose` files exist:
   - Parameterized queries / safe ORM bindings only (no string interpolation in SQL or unvalidated operator dicts in Mongo/NoSQL).
   - Least-privilege DB credentials, TLS (`sslmode=require`/`verify-full`), no public `0.0.0.0` DB ports in Docker, SQLite file permissions protected, Redis auth enabled.
4. **Audit general AppSec**:
   - Command injection (`shell=True`), unsafe deserialization (`pickle.loads`, `yaml.load`), path traversal, SSRF, `verify=False`, CORS `*` + credentials, cookie flags (`HttpOnly`, `Secure`, `SameSite`), missing auth/RBAC checks.
5. **Report & Verify**:
   - **Never print full secrets** — mask values (`ab****yz`).
   - Group by severity (`CRITICAL` -> `HIGH` -> `MEDIUM` -> `LOW`) with `file:line`, impact, and concrete fix snippet.
   - Ask user confirmation before applying fixes; after fixes, re-run `scan_code_security.py` and existing tests to confirm zero remaining `CRITICAL`/`HIGH` hits.
