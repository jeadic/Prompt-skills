# Deep Security Audit Checklist

## 1. Credentials, Secrets & Cryptography

- **Password hashing**: Require `argon2` (`Argon2id`), `bcrypt` (cost >= 12), `scrypt`, or `PBKDF2-HMAC-SHA256` (>= 600k iterations). Reject MD5, SHA-1, raw SHA-256/512, or reversible encryption for user passwords.
- **Secrets at rest (API keys, OAuth tokens, DB creds stored by app)**: Require authenticated encryption (`AES-256-GCM`, `ChaCha20-Poly1305`, `cryptography.fernet.Fernet`). Reject `AES-ECB`, `DES`/`3DES`, RC4, hardcoded keys/salts, or reused/static IVs/nonces.
- **Key management**: Master encryption keys and signing secrets (`JWT_SECRET`, `APP_KEY`) must come from env vars or KMS/vault, fail fast if unset in prod (no fallback like `os.getenv("SECRET", "dev-secret")`).
- **CSPRNG**: Tokens, session IDs, reset codes, and nonces must use `secrets` (Python), `crypto.randomBytes` (Node), or `crypto/rand` (Go) — never `random` or `Math.random()`.

## 2. Database Security (SQL & NoSQL)

- **Query safety**:
  - SQL: Bound parameters (`?`, `%s`, `$1`, `:name`) everywhere; validate dynamic identifiers (`ORDER BY`, table/column names) against strict allowlists.
  - MongoDB: Sanitize user input against operator injection (`$ne`, `$gt`, `$regex`, `$where`); enforce schema/type checks.
  - Redis: Require `requirepass`/ACL, disable or restrict `FLUSHALL`/`CONFIG`/`EVAL` when untrusted input exists, use TLS (`rediss://`) over untrusted networks.
- **Connections & transport**: Require TLS (`sslmode=require` or `verify-full`, `tls=true`), no embedded admin passwords in committed connection strings.
- **Least privilege & exposure**:
  - App DB user has only needed schema/table privileges (never `postgres`, `root`, `sa`).
  - Docker/Compose: Bind DB ports to `127.0.0.1:5432:5432` or internal Docker network only (never `5432:5432` on `0.0.0.0` in prod).
  - SQLite: Store outside webroot, restrict filesystem permissions (`0600`), enable `PRAGMA foreign_keys = ON`, never expose `.db` via static file serving.
- **Backups & migrations**: Ensure migrations/dumps do not seed weak default admin passwords or leave unencrypted dumps in public/repo paths.

## 3. Application & Transport Security

- **Auth & Sessions**: Constant-time secret comparisons (`hmac.compare_digest` / `crypto.timingSafeEqual`), JWT algorithm pinned (reject `alg: none`), cookies with `HttpOnly`, `Secure`, `SameSite=Lax|Strict`.
- **Execution & parsing**: Avoid `shell=True`, `eval`/`exec`, `pickle.loads`, `yaml.load` (require `yaml.safe_load`), and unvalidated file paths (`Path.resolve()` checked against base dir).
- **Network**: Verify TLS certs (`verify=True`, no `NODE_TLS_REJECT_UNAUTHORIZED=0`), validate external URLs against private IP ranges to prevent SSRF, avoid `Access-Control-Allow-Origin: *` paired with `Allow-Credentials: true`.
