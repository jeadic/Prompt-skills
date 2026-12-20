# `grill-me` Interview Matrix (`docker-test-lab`)

Ask at most 2–3 focused questions per turn, with numbered options and a `[Recommended]` default. Pre-fill anything already visible in workspace files (`Dockerfile`, `install.sh`, `pyproject.toml`, `package.json`).

## Branch 1 — Machine, Mode & Distro

- **Execution mode**:
  - `[1]` Single ephemeral container (`docker_run`, `[Recommended]` for CLI/installer/unit/permission tests — always run the real `install.sh` on a clean distro image and mirror production topology/ports/proxy, never bypass or alter the install method)
  - `[2]` Multi-container Compose stack (`compose_up` inside `DOCKER_ALLOWED_DIRS`, for DB/API/proxy integration)
- **Distro / Base Image**:
  - Debian/Ubuntu: `debian:bookworm-slim` (`[Recommended]` general Linux), `ubuntu:24.04`
  - Alpine (musl / BusyBox / `doas`): `alpine:3.20`
  - RPM family: `rockylinux:9`, `fedora:41`
  - Language runtimes: `python:3.13-slim`, `node:22-slim`, `golang:1.23-alpine`
- **Resources & Network**:
  - Defaults: `cpus=2`, `memory="1g"`, `pids_limit=256`, `network="bridge"` (or `"none"` for offline tests; `host` is blocked by MCP).
  - Ports (optional): `127.0.0.1:<1024..65535>:<container_port>`.

## Branch 2 — Folders, Uploads & Mounts

- **Code transfer**: `container_upload(container, local_dir="<project_dir>", remote_dir="/workspace")` (`[Recommended]`).
- **Host mounts** *(optional)*: Only `:ro` mounts or named volumes inside `DOCKER_ALLOWED_DIRS` (e.g., `<DOCKER_ALLOWED_DIRS>/my-stack:/src:ro`).
- **Target paths inside container**: Ask which folders tests will read/write (e.g., `/workspace`, `/usr/local/bin`, `/opt/app`, `~/.local/bin`, `/var/lib/app`) and `workdir` (default `/workspace`).

## Branch 3 — Users & Privileges (Inside MCP Sandbox)

Remember `docker-remote` enforces `--cap-drop=ALL` and `no-new-privileges` on `docker_run` (no `--privileged`, no host PID/systemd init):
- **Privilege scenarios to test** *(switch identity via `docker_exec(user=...)`, since `no-new-privileges` blocks setuid `sudo`/`doas` inside the container)*:
  - `[1]` Both `docker_exec(user="root")` and unprivileged `docker_exec(user="testuser")` (`[Recommended]` for installers/apps)
  - `[2]` Unprivileged rootless only (`useradd -m testuser` + `~/.local`, verify zero root writes)
  - `[3]` Non-escalating fallback behavior (verify installer/CLI handles missing `sudo`/`doas` cleanly under `no-new-privileges`)
  - `[4]` Root-only quick smoke test (`docker_exec` default `root`)
- **Filesystem permissions**: Specify any required `chmod`/`chown`/read-only checks.

## Branch 4 — Test Suite & Pass Criteria

Confirm exact test types and pass criteria:
- Functional / unit / integration suite (`pytest`, `npm test`, `go test`, custom script)
- Installer matrix (`sh install.sh --user`, `--rootless`, `--dry-run --yes`, `--help`, idempotent re-run)
- Permission & negative tests (unprivileged user denied writing protected paths, non-200 error handling, health endpoint check)
- Whether to test sequentially in 1 container or fan out 1 ephemeral container per distro.

## Spec Summary Before Launch

Before provisioning, present a 5-line spec summary (`Mode/Images`, `Resources/Net`, `Folders/Uploads`, `Users/Privileges`, `Tests + Cleanup`) and ask the user to confirm.

