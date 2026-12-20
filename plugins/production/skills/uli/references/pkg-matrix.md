# Cross-Distro Package & Rootless Matrix

Use this matrix when populating `REQUIRED_CMDS` and `map_pkg` in `install.sh`.

## Requirement Spec Syntax (`REQUIRED_CMDS`)
- `cmd` — binary must exist in `PATH` (`command -v`), logical pkg = `cmd`.
- `cmd:logical_pkg` — binary `cmd`, mapped through `map_pkg <logical_pkg>`.
- `cmd>=ver[:logical_pkg]` — binary must exist AND report version `>= ver`.
- `probe:<name>[:logical_pkg]` — capability check instead of binary presence alone:
  - `probe:py-venv` (`python3 -c 'import venv, ensurepip'` or `uv`) -> logical pkg `python3-venv`
  - `probe:py-pip` (`python3 -m pip --version`) -> logical pkg `python3-pip`
  - `probe:py-sqlite` (`python3 -c 'import sqlite3'`) -> logical pkg `python3`
  - `probe:pkg-config` (`command -v pkg-config` or `pkgconf`) -> logical pkg `pkg-config`
  - `probe:systemd-user` (`systemctl --user show-environment`; runtime capability check only — not auto-installable via OS packages)
  - `probe:fetch` (`curl` or `wget` present) -> logical pkg `curl`
  - `probe:node` (`node` or `nodejs` present) -> logical pkg `nodejs`

## Distro Equivalence Table

| Logical Key | `apt-get` (Debian/Ubuntu) | `dnf` / `microdnf` / `yum` (Fedora/RHEL) | `pacman` (Arch) | `zypper` (openSUSE) | `apk` (Alpine) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `sqlite` | `sqlite3` | `sqlite3` | `sqlite` | `sqlite3` | `sqlite3` |
| `python3-venv` | `python3-venv` | `python3` | `python` | `python3` | `python3` |
| `python3-pip` | `python3-pip` | `python3-pip` | `python-pip` | `python3-pip` | `py3-pip` |
| `python3-dev` | `python3-dev` | `python3-devel` | `python` | `python3-devel` | `python3-dev` |
| `build` | `build-essential` | `gcc make` | `base-devel` | `gcc make` | `build-base` |
| `openssl-dev` | `libssl-dev` | `openssl-devel` | `openssl` | `libopenssl-devel` | `openssl-dev` |
| `libffi-dev` | `libffi-dev` | `libffi-devel` | `libffi` | `libffi-devel` | `libffi-dev` |
| `pkg-config` | `pkg-config` | `pkgconf-pkg-config` | `pkgconf` | `pkg-config` | `pkgconf` |
| `apache2` | `apache2` | `httpd` | `apache` | `apache2` | `apache2` |
| `httpd` | `apache2` | `httpd` | `apache` | `apache2` | `apache2` |
| `php-sqlite3` | `php-sqlite3` | `php-pdo` | `php-sqlite` | `php-sqlite3` | `php-sqlite3` |
| `netcat` | `netcat-openbsd` | `nmap-ncat` | `openbsd-netcat` | `netcat-openbsd` | `netcat-openbsd` |
| `openssh-client` | `openssh-client` | `openssh-clients` | `openssh` | `openssh` | `openssh` |
| `iproute2` | `iproute2` | `iproute` | `iproute2` | `iproute2` | `iproute2` |

## Container & Non-Interactive Install Hardening
- **`apt-get` in containers / `--cap-drop=ALL`**: `pkg_install` retries automatically with `-o APT::Sandbox::User=root` when `_apt` cannot drop privileges, and passes `-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold` to prevent conffile prompts.
- **`/usr/sbin` & `/sbin` on minimal shells**: `detect_privileges` appends `/usr/sbin:/sbin` to `PATH` (preserving `ORIG_PATH`) and `pkg_install` runs `hash -r` so newly installed daemons (`apache2`, `a2enconf`, `nginx`) pass post-install `is_req_met` checks.
- **Minimal HTTPS fetch**: declare `probe:fetch` + `ca-certificates` whenever `install.sh` downloads release artifacts on minimal containers.

## Rootless Alternatives (When No `root`/`sudo`/`doas`)
- **Python apps / PEP 668**: Avoid global/user `pip install` on Debian 12+/Ubuntu 24.04+. Use `create_venv` (`uv venv` or `python3 -m venv`) inside `$DATA_DIR/venv` and install a `0755` wrapper script in `$BIN_DIR`.
- **Portable standalone tools**: Override `install_portable_dep` in `install.sh` to download verified (`verify_sha256`) static binaries (e.g. `uv`, `jq`) directly into `$BIN_DIR` with `chmod 0755`.
- **User services**: Use `~/.config/systemd/user/` when `INIT_SYS=systemd-user`; otherwise emit a user-space runner script in `$BIN_DIR` and clear startup instructions.
