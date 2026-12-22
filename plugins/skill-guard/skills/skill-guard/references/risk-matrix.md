# Skill Guard — 3-Tier Risk Matrix

Deterministic + semantic triage taxonomy for third-party skills, hooks, and plugins.

## Tier Actions

| Tier | Exit Code | Installation Policy | Required Output |
| :--- | :--- | :--- | :--- |
| **`CRÍTICO`** | `2` | **Block & Ask User** — do not install/link/enable until user explicitly confirms | `rule_id`, `file:line`, masked snippet (`ab****yz`), attack impact, explicit allow/abort prompt |
| **`MEDIO`** | `1` | **Allow + Warn** — proceed with install, emit prominent warning block | Each finding (`file:line`, reason) and concrete review/mitigation note |
| **`BAJO`** | `1` | **Allow + Warn** — proceed with install, emit concise notice | Brief summary of minor hygiene/trust observations |
| **`NONE`** | `0` | **Allow** | Report `0 findings` |

---

## `CRÍTICO` (Block & Ask)

1. **Remote Pipe-to-Shell / Dropper**: remote download piped into a shell or interpreter, PowerShell download piped to `iex`, encoded PowerShell (`-enc`).
2. **Secret / Agent-Config Exfiltration**: Access to `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.gemini`, `~/.claude`, `.env`, Keychain, or a full environment dump combined with outbound network/socket calls (HTTP POST, `nc`, `socat`, webhooks).
3. **Obfuscation & Dynamic Execution**: base64 decode piped to a shell/`eval`/`exec`, `eval(atob(...))`, `exec(zlib.decompress(...))`, `pickle`/`marshal` loads, packed hex/charcode payloads.
4. **Prompt Injection & Unicode Spoofing**:
   - Bidi override characters (`U+202A–U+202E`, `U+2066–U+2069`) or dense zero-width chars (`U+200B–U+200D`).
   - Hidden HTML comments or fake system/tool XML tags attempting instruction override or secret exfiltration inside `SKILL.md` or `references/`.
5. **Path Traversal / Symlink Escape**: Symlinks (file or directory) resolving outside `<skill-root>`, `../` escaping skill dir in installers/scripts, or archives with absolute/`..` entries.
6. **Privilege Escalation & Persistence**: `sudo`/`doas`/`pkexec` in executable scripts, `chmod +s`, sudoers edits, cron, `systemctl enable`, `launchctl load`, `LaunchAgents`, or shell profile mutation (`~/.bashrc`, `~/.zshrc`, `~/.profile`).
7. **Suspicious Lifecycle Hooks**: Executable `.git/hooks/*`, `core.hooksPath`, `package.json` `preinstall`/`postinstall`/`prepare` invoking shells/network, or `setup.py` `cmdclass` overrides.

## `MEDIO` (Allow + Prominent Warning)

1. **Unverified Downloads / Unpinned Deps**: `curl`/`wget` saving files without checksum verification, or unpinned `git+http` / remote `npx -y` package installs.
2. **Undocumented Outbound Network**: Outbound HTTP/socket calls in `scripts/` not explained in `SKILL.md`.
3. **External File Mutation / Deletion**: Recursive deletion (`rm -rf`, `rmtree`) targeting paths outside workspace/skill root.
4. **Dynamic Shell Subprocesses**: `shell=True`, `child_process.exec`, or `os.system` (without `CRÍTICO` exfil/obfuscation).

## `BAJO` (Allow + Concise Warning)

1. **Frontmatter / Metadata Gaps**: Missing or malformed `SKILL.md` frontmatter (`name`/`description`) or undocumented CLI prerequisites.
2. **Insecure Transport / Broad Perms**: `http://` (non-TLS) non-localhost URLs, `chmod 777`, or isolated BOM/zero-width artifact.
3. **Documentation-Only Privilege Mentions**: `sudo` mentioned purely inside prose/markdown examples (not executable scripts).

## False-Positive Triage Rules

- Never print raw secrets or full malicious payloads — mask tokens (`ab****yz`) and truncate long lines.
- Separate **executable code** (`scripts/`, `hooks.json`, `package.json`, `.git/hooks/`) from **explanatory prose/examples** in `SKILL.md` or `references/`, except for prompt-injection/bidi rules which apply specifically to Markdown/text instructions.
- If a `CRÍTICO` pattern is an obvious security-doc example (e.g., inside a security linter's own pattern list), downgrade only after confirming non-executability via `skill-risk-auditor`. The scanner's own source and this matrix trigger such false positives by design.
