# Deep Security Hardening Checklist

Use alongside `deep_scan.py` across the 4 audit domains.

## 1. Auth, Admin Routes & Rate Limiting (`auth-access-auditor`)

- **Authentication**: Constant-time comparison (`hmac.compare_digest` / `crypto.timingSafeEqual`), JWT algorithm pinned (`HS256`/`RS256`, reject `alg: none` + `kid` path traversal), short-lived access tokens + rotating refresh tokens.
- **Password hashing**: `Argon2id`, `bcrypt` (`cost >= 12`), `scrypt`, or `PBKDF2-HMAC-SHA256` (`>= 600k` iterations). Reject MD5/SHA1/raw SHA256.
- **Admin routes**: Default-deny auth + server-side role/permission check on every handler/route (never rely only on hidden UI routes or client flags); separate admin middleware; require re-auth/MFA for destructive ops.
- **Recovery/reset links**: CSPRNG token (`>= 32` bytes), store **only hash** of token in DB, strict short TTL (`<= 15–30 min`), single-use invalidation on use/rotation, uniform non-enumerating response.
- **Rate limiting & brute-force**: Throttle login, MFA, password reset, registration, file uploads, and expensive API endpoints (`429 Retry-After`); account/IP backoff.
- **Suspicious activity logging**: Log failed logins, lockouts, role/admin changes, token reuse, rate-limit bursts, and authz denials with timestamp/actor/IP/request-id — **never log passwords, tokens, or session IDs**.

## 2. Browser Keys, Edge, Transport & Sessions (`client-edge-auditor`)

- **Remove browser API keys**: No private/paid API keys, service-role keys, or signing secrets in frontend code, `VITE_*`, `NEXT_PUBLIC_*`, `REACT_APP_*`, HTML, or client bundles; proxy calls through authenticated backend routes.
- **HTTPS & HSTS**: Redirect HTTP -> HTTPS at edge/app; set `Strict-Transport-Security: max-age=31536000; includeSubDomains` behind TLS.
- **Session cookies**: `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`), `__Host-` / `__Secure-` prefixes where supported, regenerate session ID on login/privilege change, bounded idle + absolute lifetime.
- **CSRF protection**: Synchronizer token or double-submit cookie + `SameSite` + server `Origin`/`Referer` check on state-changing routes using cookies.
- **CORS restriction**: Explicit origin allowlist from config; never `Access-Control-Allow-Origin: *` (especially never with `Access-Control-Allow-Credentials: true`).
- **XSS protection**: Contextual escaping by default, zero unsanitized `innerHTML`/`dangerouslySetInnerHTML`/`v-html`/`{@html}`; sanitize untrusted HTML via DOMPurify/Sanitizer API.
- **Security headers**: `Content-Security-Policy` (no `unsafe-inline`/`unsafe-eval` scripts where avoidable; `frame-ancestors 'none'` or `'self'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.

## 3. Server Validation, DB, Uploads & Production Mode (`server-db-auditor`)

- **Server-side validation**: Validate types, lengths, ranges, enums, and business rules on the server (Zod/Pydantic/Joi/validator) even when client validation exists; reject unexpected fields (`forbid`/strip).
- **Parameterized queries**: Bound placeholders everywhere (`$1`, `?`, `%s`, `:name`); allowlist dynamic `ORDER BY`/column/table identifiers; sanitize Mongo/NoSQL operators (`$ne`, `$where`, `$regex`).
- **Database protection**: TLS connections (`sslmode=require`/`verify-full`), least-privilege app role (never `postgres`/`root`/`sa`), DB ports bound to `127.0.0.1` or internal Docker network only, SQLite outside webroot with `0600`.
- **Upload limits**: Enforce allowlist of extensions + server-side MIME/magic-byte inspection, strict max file size and per-user quota, random UUID filenames, store outside webroot/executable paths, `Content-Disposition: attachment` on download.
- **Debug off in production**: `DEBUG=False`, `NODE_ENV=production`, disable stack traces, Werkzeug debugger, `/docs`/`/swagger`/`/graphql` playgrounds, and dev test endpoints in production.
- **Environment variables**: `.env` excluded from Git and Docker images; fail fast at startup if required prod secrets are missing (no weak fallback strings).

## 4. Dependencies, Exposed Files & Secret Leaks (`supply-leak-auditor`)

- **Vulnerable dependencies**: Run ecosystem audit (`npm audit`, `pnpm audit`, `pip-audit`, `cargo audit`, `govulncheck`, `composer audit`) and upgrade/patch vulnerable packages.
- **Unused packages**: Identify and remove unused dependencies (`knip`, `depcheck`, `vulture`/import diff, `go mod tidy`, `cargo machete`) to shrink attack surface.
- **Exposed files**: Block/remove `.env*`, `.git/`, `*.sql`, `*.sqlite`, `*.bak`, `*.old`, `*.pem`, `*.key`, and public `*.map` sourcemaps from webroot/static/Docker/Nginx configs.
- **Git / Forgejo / remote secret leaks**: Scan commit history (`deep_scan.py --git-history`), branches/tags, and Forgejo issues/PRs/comments if applicable.
- **Key revocation & rotation**: Treat any leaked secret in Git/Forgejo/bundles as permanently compromised — **revoke & rotate immediately**, audit access logs, then scrub history (`git filter-repo`) + force-push if appropriate.

