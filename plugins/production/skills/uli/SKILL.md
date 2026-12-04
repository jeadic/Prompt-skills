---
name: uli
description: >-
  Use when creating or refactoring a Universal Linux Installer (`install.sh`)
  compatible across Linux distributions, shells/consoles (TTY, curl|sh, CI),
  init systems (systemd/openrc), and user privilege levels (root, sudo, doas,
  or unprivileged ~/.local).
---

# ULI — Universal Linux Installer

Generate a rock-solid, strict POSIX `#!/bin/sh` `install.sh` tailored to the target project.

## Workflow

1. **Inspect project first, interview missing gaps (short)**:
   Check repo manifests (`README.md`, `Dockerfile`, `Makefile`, `systemd/`, `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`) before asking. Ask only undecided items:
   - Requires `root` (`REQUIRE_ROOT=1`, e.g. system service/ports) or adaptable with `~/.local` user fallback (`REQUIRE_ROOT=0`)?
   - System package dependencies, install source (local repo vs release archive + SHA-256), and service management (`systemd`/`openrc`/none)?
2. **Start from [install.template.sh](./resources/install.template.sh)**:
   Customize project metadata (`APP_NAME`, `APP_VERSION`, `REQUIRE_ROOT`), dependency mapping, install/uninstall steps, and service unit logic.
3. **Strict Portability & Safety Rules**:
   - **Pure POSIX `sh` only**: `#!/bin/sh` + `set -eu`. Never use bashisms (`[[ ... ]]`, arrays, `local`, `source`, `<<<`, `echo -e`, `set -o pipefail`).
   - **Console/TTY safe**: Detect interactive TTY vs `curl | sh` pipe vs `CI`; disable ANSI colors on non-TTY or `NO_COLOR`. Prompt only when interactive and `--yes` is not set.
   - **Privilege adaptive**: Detect `root` (`id -u = 0`), `sudo`, `doas`, or unprivileged user (`--user` / `~/.local`). Abort clearly if `REQUIRE_ROOT=1` and no escalation tool exists.
   - **Distro & init agnostic**: Detect `/etc/os-release`, arch (`amd64`/`arm64`), package manager (`apt-get`, `dnf`, `yum`, `pacman`, `zypper`, `apk`, `xbps-install`, `brew`), and init (`systemd`, `openrc`, `runit`, `none`).
   - **Detect & install missing deps**: Populate `REQUIRED_CMDS` (`cmd` or `cmd:logical_pkg`) and call `ensure_deps` so it checks `command -v` first, maps distro package names via `map_pkg`, installs only missing packages, and re-verifies after install.
   - **Standard CLI & safety**: Support `--prefix`, `--user`, `--yes/-y`, `--dry-run`, `--uninstall`, `--help`; clean temp dirs via `trap`; verify SHA-256 checksums for remote downloads; never hardcode secrets.
   - **Line endings**: Ensure `install.sh` uses **LF (`\n`)**, never CRLF (`\r\n`), especially when authored on Windows.
4. **Mandatory Verification**:
   - Run `sh -n install.sh` (and `shellcheck -s sh install.sh` if installed).
   - Verify LF line endings (`python -c "assert b'\\r\\n' not in open('install.sh','rb').read()"`).
   - Run smoke checks: `sh install.sh --help` and `sh install.sh --dry-run --yes`.
