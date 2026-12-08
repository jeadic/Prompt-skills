---
name: uli
description: >-
  Use when creating or refactoring a Universal Linux Installer (`install.sh`)
  compatible across Linux distributions, shells/consoles (TTY, curl|sh, CI),
  init systems (systemd/openrc), and privilege levels (root, sudo, doas, or
  strictly rootless ~/.local).
---

# ULI — Universal Linux Installer

Generate a strict POSIX `#!/bin/sh` `install.sh` that validates all prerequisites before writing, works in rootless and privileged environments, and ships executable by default.

## Workflow

1. **Inspect project manifests first**:
   Read `README.md`, `Dockerfile`, `Makefile`, `systemd/`, `pyproject.toml`, `package.json`, `Cargo.toml`, and `go.mod`. Extract EVERY requirement before writing:
   - System binaries, minimum versions (`cmd>=ver`), C headers/build tools, and **capability probes** (e.g., `probe:py-venv`, `probe:py-pip`, `probe:pkg-config`, `probe:systemd-user` — never rely on `command -v python3` alone when venv/pip is needed).
   - `REQUIRE_ROOT=1` (system ports/service) vs `REQUIRE_ROOT=0` (rootless XDG `~/.local` fallback), `SUPPORTED_ARCHES`, `MIN_DISK_MB`, and portable rootless dependencies (`install_portable_dep` + `verify_sha256`).
   Ask the user only for undecided items.
2. **Customize from [install.template.sh](./resources/install.template.sh)**:
   Consult [pkg-matrix.md](./references/pkg-matrix.md) to populate `REQUIRED_CMDS` and `map_pkg`:
   - **Pure POSIX `sh` (`#!/bin/sh` + `set -eu`)**: zero bashisms (`[[`, arrays, `local`, `source`, `<<<`, `echo -e`, `pipefail`) and zero non-POSIX flags (`grep -a`). Guard `read` under `set -eu` (`|| var=""`).
   - **Universal & rootless**: support `--user` (XDG paths, `sudo`/`doas` allowed for system deps if present) and `--rootless` (zero escalation; use `brew`/`nix-env`/`install_portable_dep`, venv isolation for PEP 668 via `create_venv`, `systemd-user` fallback, and `ensure_path_hint`).
   - **Preflight before install**: run `preflight_checks` + `ensure_deps` before `do_install`; re-verify every requirement after `pkg_install` so nothing is left uninstalled.
   - **Default executable permissions & LF**: apply `chmod 0755 install.sh` (and `git update-index --chmod=+x install.sh` in git repos), use `install_bin` (`0755`) for installed binaries/wrappers, and enforce **LF (`\n`)** line endings.
3. **Verify with `uli-verifier`**:
   - Read [uli-verifier-soul.md](./references/uli-verifier-soul.md), define `uli-verifier` (`EnableWriteTools: false`), and invoke it in background on `<install.sh>` + repo root (fallback: run checks directly if subagents are unavailable).
   - Required passing checks: `[ -x install.sh ]`, LF-only check, `sh -n install.sh`, `shellcheck -s sh install.sh` (if installed), and smoke runs `--help`, `--version`, `--dry-run --yes`, `--dry-run --yes --rootless`.
