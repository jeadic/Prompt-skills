---
name: uli
description: >-
  Use when creating or refactoring a Universal Linux Installer (`install.sh`)
  compatible across Linux distributions, shells/consoles (TTY, curl|sh, CI),
  init systems (systemd/openrc), and privilege levels (root, sudo, doas, or
  strictly rootless ~/.local). Do not use for running container tests without
  authoring or refactoring `install.sh` (use `docker-test-lab` instead).
---

# ULI — Universal Linux Installer

Generate a strict POSIX `#!/bin/sh` `install.sh` that validates all prerequisites before writing, works in rootless and privileged environments, and ships executable by default.

## Workflow

1. **Inspect project manifests first**:
   Read `README.md`, `Dockerfile`, `Makefile`, `systemd/`, `pyproject.toml`, `package.json`, `Cargo.toml`, and `go.mod`. Extract EVERY requirement before writing:
   - System binaries, minimum versions (`cmd>=ver`), C headers/build tools, HTTPS certs (`probe:fetch ca-certificates`), web/service runtimes (`apache2`/`nginx`/`php`), and **capability probes** (`probe:py-venv`, `probe:py-pip`, `probe:py-sqlite`, `probe:pkg-config`, `probe:systemd-user` — never rely on `command -v python3` alone when venv/ensurepip/pip/sqlite is needed).
   - `REQUIRE_ROOT=1` (system ports/service) vs `REQUIRE_ROOT=0` (rootless XDG `~/.local` fallback), `SUPPORTED_ARCHES`, `MIN_DISK_MB`, and portable rootless dependencies (`install_portable_dep` + `verify_sha256`).
   Ask the user only for undecided items.
2. **Customize from [install.template.sh](./resources/install.template.sh)**:
   Consult [pkg-matrix.md](./references/pkg-matrix.md) to populate `REQUIRED_CMDS` and `map_pkg`:
   - **Pure POSIX `sh` (`#!/bin/sh` + `set -eu`)**: zero bashisms (`[[`, arrays, `local`, `source`, `<<<`, `echo -e`, `pipefail`) and zero non-POSIX flags (`grep -a`). Guard `read` under `set -eu` (`|| var=""`).
   - **Universal & rootless**: support `--user` (XDG paths, `sudo`/`doas` allowed for system deps if present) and `--rootless` (zero escalation; use `brew`/`nix-env`/`install_portable_dep`, venv isolation for PEP 668 via `create_venv`, `systemd-user` fallback, and `ensure_path_hint`).
   - **Preflight before install**: run `preflight_checks` + `ensure_deps` before `do_install`; install missing packages non-interactively (including `microdnf` and container `_apt` sandbox fallback), clear shell hash cache (`hash -r`), and re-verify every requirement after `pkg_install` so nothing is left uninstalled.
   - **Services, web roots & configs**: if the app runs behind a web server or daemon, install drop-in config (`conf-available/*.conf` + `a2enconf`), normalize CRLF (`tr -d '\r'`) on config files like `.htaccess`, remove distro default placeholder `index.html` only when matching default banner, reload the daemon after `a2enmod`/`a2enconf`, and ensure runtime env files are readable (`0640 root:<service_user>`) or passed via `SetEnv`/unit `EnvironmentFile`.
   - **Default executable permissions & LF**: apply `chmod 0755 install.sh` (and `git update-index --chmod=+x install.sh` in git repos), use `install_bin` (`0755`) for installed binaries/wrappers, and enforce **LF (`\n`)** line endings.
3. **Verify with `uli-verifier`**:
   - Read [uli-verifier-soul.md](./references/uli-verifier-soul.md), define `uli-verifier` (`EnableWriteTools: false`), and invoke it in background on `<install.sh>` + repo root (fallback: run checks directly if subagents are unavailable).
   - Required passing checks: `[ -x install.sh ]`, LF-only check, `sh -n install.sh`, `shellcheck -s sh install.sh` (if installed), and smoke runs `--help`, `--version`, `--dry-run --yes`, `--dry-run --yes --rootless`.
4. **Live container verification loop (`docker-test-lab`)**:
   - Whenever `docker-remote` MCP is available and the user requests live/environment validation, hand off to **`docker-test-lab`** to run the **real `install.sh`** (never a simulated `Dockerfile` `COPY`) on a fresh target-distro container, start the service, and test live HTTP/CLI/permission behavior.
   - When `docker-test-lab` reports any failure (missing packages, wrong ports, default placeholder pages, stale daemon config, fallback data paths, or permission errors), loop back to Steps 2–3 to fix `install.sh` and re-test inside a clean container until all checks pass.
