#!/bin/sh
# Universal Linux Installer (POSIX sh) — generated with ULI
set -eu

APP_NAME="my-app"
APP_VERSION="0.1.0"
REQUIRE_ROOT=0        # 1 = require root/sudo/doas; 0 = adaptive XDG/rootless fallback
SUPPORTED_ARCHES=""   # Space-separated (e.g. "amd64 arm64"); empty = any
MIN_DISK_MB=20        # Minimum free disk space in MB at install target
# Space-separated requirements:
#   "cmd" | "cmd:logical_pkg" | "cmd>=ver[:logical_pkg]" | "probe:<name>[:logical_pkg]"
# Built-in probes: py-venv, py-pip, py-sqlite, pkg-config, systemd-user, fetch, node
REQUIRED_CMDS=""

DRY_RUN=0
ASSUME_YES=0
UNINSTALL=0
FORCE_USER=0
FORCE_ROOTLESS=0
MODIFY_PATH=0
CUSTOM_PREFIX=""

# --- Console / TTY / Color Detection ---
IS_TTY=0
if [ -t 1 ]; then IS_TTY=1; fi
HAS_STDIN_TTY=0
if [ -t 0 ]; then HAS_STDIN_TTY=1; fi

has_ctrl_tty() {
    (exec </dev/tty >/dev/tty) 2>/dev/null
}

USE_COLOR=0
if [ "$IS_TTY" -eq 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-dumb}" != "dumb" ]; then
    USE_COLOR=1
fi

log()  { printf '%s\n' "$*"; }
info() { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;34m[info]\033[0m %s\n' "$*"; else printf '[info] %s\n' "$*"; fi; }
warn() { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;33m[warn]\033[0m %s\n' "$*" >&2; else printf '[warn] %s\n' "$*" >&2; fi; }
err()  { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;31m[err]\033[0m %s\n' "$*" >&2; else printf '[err] %s\n' "$*" >&2; fi; }
die()  { err "$*"; exit 1; }

# --- Cleanup Trap ---
TMP_DIR=""
cleanup() {
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}
trap cleanup EXIT INT TERM

# --- CLI Argument Parsing ---
usage() {
    cat <<EOF
Usage: $0 [options]
  --prefix DIR    Install prefix (default: /usr/local or ~/.local)
  --user          Install to XDG user paths (~/.local), using sudo only if needed for system deps
  --rootless      Strictly unprivileged mode (never invoke sudo/doas; user tools/portable only)
  --modify-path   Idempotently add install bin dir to shell profile if missing from PATH
  -y, --yes       Non-interactive mode (accept defaults)
  --dry-run       Print actions without modifying the system
  --uninstall     Remove installed files and service
  -v, --version   Show installer target version
  -h, --help      Show this help
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --prefix)
            [ "$#" -ge 2 ] || die "--prefix requires a path"
            CUSTOM_PREFIX="$2"; shift 2 ;;
        --prefix=*)
            CUSTOM_PREFIX="${1#*=}"; shift ;;
        --user)        FORCE_USER=1; shift ;;
        --rootless)    FORCE_ROOTLESS=1; FORCE_USER=1; shift ;;
        --modify-path) MODIFY_PATH=1; shift ;;
        -y|--yes)      ASSUME_YES=1; shift ;;
        --dry-run)     DRY_RUN=1; shift ;;
        --uninstall)   UNINSTALL=1; shift ;;
        -v|--version)  printf '%s %s\n' "$APP_NAME" "$APP_VERSION"; exit 0 ;;
        -h|--help)     usage; exit 0 ;;
        *)             die "Unknown option: $1 (try --help)" ;;
    esac
done

# --- Environment, Distro, Arch, Pkg Manager, Init Detection ---
detect_env() {
    OS_NAME=$(uname -s 2>/dev/null || printf 'unknown')
    [ "$OS_NAME" = "Linux" ] || die "Unsupported OS: $OS_NAME (Linux required)"

    RAW_ARCH=$(uname -m 2>/dev/null || printf 'unknown')
    case "$RAW_ARCH" in
        x86_64|amd64)   ARCH="amd64" ;;
        aarch64|arm64)  ARCH="arm64" ;;
        armv7l|armv7)   ARCH="armv7" ;;
        i386|i686)      ARCH="386" ;;
        *)              ARCH="$RAW_ARCH" ;;
    esac

    DISTRO_ID="unknown"
    DISTRO_LIKE=""
    if [ -r /etc/os-release ]; then
        DISTRO_ID=$(awk -F= '/^ID=/{gsub(/"/,"",$2); print $2; exit}' /etc/os-release)
        DISTRO_LIKE=$(awk -F= '/^ID_LIKE=/{gsub(/"/,"",$2); print $2; exit}' /etc/os-release)
    fi

    PKG_MGR="none"
    for _pm in apt-get dnf microdnf yum pacman zypper apk xbps-install emerge nix-env brew; do
        if command -v "$_pm" >/dev/null 2>&1; then
            PKG_MGR="$_pm"; break
        fi
    done

    USER_PKG_MGR="none"
    for _upm in brew nix-env uv pipx; do
        if command -v "$_upm" >/dev/null 2>&1; then
            USER_PKG_MGR="$_upm"; break
        fi
    done

    INIT_SYS="none"
    if [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1; then
        INIT_SYS="systemd"
    elif command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
        INIT_SYS="systemd-user"
    elif command -v rc-service >/dev/null 2>&1; then
        INIT_SYS="openrc"
    elif command -v sv >/dev/null 2>&1; then
        INIT_SYS="runit"
    fi

    ENV_KIND="host"
    if [ -f /.dockerenv ] || [ -f /run/.containerenv ] || grep -qE 'docker|lxc|kubepods|containerd' /proc/1/cgroup 2>/dev/null; then
        ENV_KIND="container"
    elif grep -qi 'microsoft' /proc/version 2>/dev/null; then
        ENV_KIND="wsl"
    fi
}

# --- Privilege & XDG Path Detection ---
detect_privileges() {
    UID_NUM=$(id -u)
    PRIV_CMD=""
    PKG_PRIV_CMD=""
    PRIV_MODE="rootless"

    if [ "$FORCE_ROOTLESS" -eq 0 ]; then
        if [ "$UID_NUM" -eq 0 ]; then
            PKG_PRIV_CMD=""
            PRIV_MODE="root"
        elif command -v sudo >/dev/null 2>&1; then
            if sudo -n true 2>/dev/null || [ "$HAS_STDIN_TTY" -eq 1 ] || has_ctrl_tty; then
                PKG_PRIV_CMD="sudo"
                PRIV_MODE="sudo"
            fi
        elif command -v doas >/dev/null 2>&1; then
            if [ "$HAS_STDIN_TTY" -eq 1 ] || has_ctrl_tty; then
                PKG_PRIV_CMD="doas"
                PRIV_MODE="doas"
            fi
        fi
    fi

    if [ "$FORCE_USER" -eq 1 ]; then
        PRIV_MODE="user"
        PRIV_CMD=""
        [ "$FORCE_ROOTLESS" -eq 1 ] && PRIV_MODE="rootless"
    else
        PRIV_CMD="$PKG_PRIV_CMD"
    fi

    if [ "$REQUIRE_ROOT" -eq 1 ] && { [ "$PRIV_MODE" = "user" ] || [ "$PRIV_MODE" = "rootless" ]; }; then
        die "Root privileges required (run as root or install/configure sudo or doas; do not use --rootless)."
    fi

    if [ -n "$CUSTOM_PREFIX" ]; then
        PREFIX="$CUSTOM_PREFIX"
        BIN_DIR="${PREFIX}/bin"
        DATA_DIR="${PREFIX}/share/${APP_NAME}"
    elif [ "$PRIV_MODE" = "user" ] || [ "$PRIV_MODE" = "rootless" ]; then
        PREFIX="${HOME}/.local"
        BIN_DIR="${XDG_BIN_HOME:-$PREFIX/bin}"
        DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/${APP_NAME}"
    else
        PREFIX="/usr/local"
        BIN_DIR="${PREFIX}/bin"
        DATA_DIR="${PREFIX}/share/${APP_NAME}"
    fi

    if [ "$PRIV_MODE" = "user" ] || [ "$PRIV_MODE" = "rootless" ]; then
        CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}"
        STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/${APP_NAME}"
    else
        CONF_DIR="/etc/${APP_NAME}"
        STATE_DIR="/var/lib/${APP_NAME}"
    fi

    # Make $BIN_DIR and standard sbin dirs visible to command -v without touching ORIG_PATH
    case ":${PATH:-}:" in
        *":${BIN_DIR}:"*) ;;
        *) PATH="${BIN_DIR}:${PATH:-}"; export PATH ;;
    esac
    for _sbin in /usr/sbin /sbin; do
        if [ -d "$_sbin" ]; then
            case ":${PATH:-}:" in
                *":${_sbin}:"*) ;;
                *) PATH="${PATH}:${_sbin}"; export PATH ;;
            esac
        fi
    done
}

run_cmd() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run] %s\n' "$*"
        return 0
    fi
    "$@"
}

run_priv() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run] %s %s\n' "${PRIV_CMD:-}" "$*"
        return 0
    fi
    if [ -n "$PRIV_CMD" ]; then
        "$PRIV_CMD" "$@"
    else
        "$@"
    fi
}

run_pkg_priv() {
    if [ "$DRY_RUN" -eq 1 ]; then
        printf '[dry-run] %s %s\n' "${PKG_PRIV_CMD:-}" "$*"
        return 0
    fi
    if [ -n "$PKG_PRIV_CMD" ]; then
        "$PKG_PRIV_CMD" "$@"
    else
        "$@"
    fi
}

confirm_prompt() {
    _cp_msg="$1"
    if [ "$ASSUME_YES" -eq 1 ] || [ -n "${CI:-}" ]; then
        return 0
    fi
    if [ "$HAS_STDIN_TTY" -eq 1 ]; then
        printf '%s [y/N]: ' "$_cp_msg"
        read -r _cp_ans || _cp_ans=""
    elif has_ctrl_tty; then
        printf '%s [y/N]: ' "$_cp_msg" >/dev/tty
        read -r _cp_ans </dev/tty || _cp_ans=""
    else
        die "Non-interactive shell without TTY (e.g. curl|sh). Re-run with --yes."
    fi
    case "$_cp_ans" in
        y|Y|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

# --- Cross-Distro Package Mapping & Version Helpers ---
APT_UPDATED=0

version_ge() {
    # POSIX semver-prefix comparison: returns 0 if $1 >= $2
    awk -v v1="$1" -v v2="$2" 'BEGIN {
        n1 = split(v1, a, /[^0-9]+/);
        n2 = split(v2, b, /[^0-9]+/);
        n = (n1 > n2 ? n1 : n2);
        for (i = 1; i <= n; i++) {
            x = (i in a && a[i] != "" ? a[i] + 0 : 0);
            y = (i in b && b[i] != "" ? b[i] + 0 : 0);
            if (x > y) exit 0;
            if (x < y) exit 1;
        }
        exit 0;
    }'
}

extract_cmd_version() {
    _ec_cmd="$1"
    ("$_ec_cmd" --version 2>&1 || "$_ec_cmd" -V 2>&1 || true) | awk '
        match($0, /[0-9]+\.[0-9]+(\.[0-9]+)?/) {
            print substr($0, RSTART, RLENGTH); exit
        }'
}

map_pkg() {
    _mp_logical="$1"
    _mp_mgr="${2:-$PKG_MGR}"
    case "$_mp_logical:$_mp_mgr" in
        sqlite:apt-get|sqlite:dnf|sqlite:microdnf|sqlite:yum|sqlite:zypper|sqlite:apk) printf 'sqlite3' ;;
        sqlite:pacman|sqlite:xbps-install|sqlite:brew) printf 'sqlite' ;;
        python3-venv:apt-get)               printf 'python3-venv' ;;
        python3-venv:*)                     printf 'python3' ;;
        python3-pip:apt-get|python3-pip:dnf|python3-pip:microdnf|python3-pip:yum|python3-pip:zypper) printf 'python3-pip' ;;
        python3-pip:pacman)                 printf 'python-pip' ;;
        python3-pip:apk)                    printf 'py3-pip' ;;
        python3-pip:*)                      printf 'python3' ;;
        python3-dev:apt-get|python3-dev:apk) printf 'python3-dev' ;;
        python3-dev:dnf|python3-dev:microdnf|python3-dev:yum|python3-dev:zypper) printf 'python3-devel' ;;
        python3-dev:pacman)                 printf 'python' ;;
        build:apt-get)                      printf 'build-essential' ;;
        build:pacman)                       printf 'base-devel' ;;
        build:apk)                          printf 'build-base' ;;
        build:dnf|build:microdnf|build:yum|build:zypper) printf 'gcc make' ;;
        openssl-dev:apt-get)                printf 'libssl-dev' ;;
        openssl-dev:apk)                    printf 'openssl-dev' ;;
        openssl-dev:dnf|openssl-dev:microdnf|openssl-dev:yum) printf 'openssl-devel' ;;
        openssl-dev:zypper)                 printf 'libopenssl-devel' ;;
        openssl-dev:pacman)                 printf 'openssl' ;;
        libffi-dev:apt-get|libffi-dev:apk)  printf 'libffi-dev' ;;
        libffi-dev:dnf|libffi-dev:microdnf|libffi-dev:yum|libffi-dev:zypper) printf 'libffi-devel' ;;
        libffi-dev:pacman)                  printf 'libffi' ;;
        pkg-config:apt-get|pkg-config:zypper) printf 'pkg-config' ;;
        pkg-config:dnf|pkg-config:microdnf|pkg-config:yum) printf 'pkgconf-pkg-config' ;;
        pkg-config:pacman|pkg-config:apk)   printf 'pkgconf' ;;
        nodejs:pacman|nodejs:apk|nodejs:dnf|nodejs:microdnf|nodejs:yum|nodejs:zypper|nodejs:apt-get) printf 'nodejs' ;;
        apache2:dnf|apache2:microdnf|apache2:yum) printf 'httpd' ;;
        apache2:pacman)                     printf 'apache' ;;
        httpd:apt-get|httpd:apk|httpd:zypper) printf 'apache2' ;;
        httpd:pacman)                       printf 'apache' ;;
        php-sqlite3:dnf|php-sqlite3:microdnf|php-sqlite3:yum) printf 'php-pdo' ;;
        php-sqlite3:pacman)                 printf 'php-sqlite' ;;
        netcat:apt-get|netcat:apk|netcat:zypper) printf 'netcat-openbsd' ;;
        netcat:dnf|netcat:microdnf|netcat:yum) printf 'nmap-ncat' ;;
        netcat:pacman)                      printf 'openbsd-netcat' ;;
        openssh-client:dnf|openssh-client:microdnf|openssh-client:yum) printf 'openssh-clients' ;;
        openssh-client:pacman|openssh-client:apk|openssh-client:zypper) printf 'openssh' ;;
        iproute2:dnf|iproute2:microdnf|iproute2:yum) printf 'iproute' ;;
        *)                                  printf '%s' "$_mp_logical" ;;
    esac
}

_apt_exec() {
    if run_pkg_priv env DEBIAN_FRONTEND=noninteractive apt-get "$@"; then
        return 0
    fi
    # Fallback when _apt sandbox user fails inside --cap-drop / userns containers
    run_pkg_priv env DEBIAN_FRONTEND=noninteractive apt-get -o APT::Sandbox::User=root "$@"
}

pkg_install() {
    [ "$#" -gt 0 ] || return 0
    if [ "$FORCE_ROOTLESS" -eq 1 ] && [ "$PKG_MGR" != "brew" ] && [ "$PKG_MGR" != "nix-env" ]; then
        return 1
    fi
    if [ "$UID_NUM" -ne 0 ] && [ -z "$PKG_PRIV_CMD" ] && [ "$PKG_MGR" != "brew" ] && [ "$PKG_MGR" != "nix-env" ]; then
        return 1
    fi
    info "Installing missing packages ($PKG_MGR): $*"
    case "$PKG_MGR" in
        apt-get)
            if [ "$APT_UPDATED" -eq 0 ]; then
                _apt_exec update -qq
                APT_UPDATED=1
            fi
            _apt_exec install -y -qq -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "$@" ;;
        dnf)          run_pkg_priv dnf install -y -q "$@" ;;
        microdnf)     run_pkg_priv microdnf install -y -q "$@" ;;
        yum)          run_pkg_priv yum install -y -q "$@" ;;
        pacman)       run_pkg_priv pacman -Sy --noconfirm --needed "$@" ;;
        zypper)       run_pkg_priv zypper --non-interactive install -y "$@" ;;
        apk)          run_pkg_priv apk add --no-cache "$@" ;;
        xbps-install) run_pkg_priv xbps-install -Sy "$@" ;;
        emerge)       run_pkg_priv emerge --quiet "$@" ;;
        nix-env)
            for _nx in "$@"; do
                run_cmd nix-env -iA "nixpkgs.${_nx}"
            done ;;
        brew)         run_cmd brew install "$@" ;;
        *)            return 1 ;;
    esac
    hash -r 2>/dev/null || true
}

# Optional project-specific rootless installer hook (override in customized install.sh)
install_portable_dep() {
    # Return 0 if handled (e.g. static binary downloaded + SHA-256 verified into $BIN_DIR), 1 otherwise.
    return 1
}

try_rootless_install() {
    _tri_pkgs="$*"
    [ -n "$_tri_pkgs" ] || return 0
    _tri_left=""
    for _tri_p in $_tri_pkgs; do
        if install_portable_dep "$_tri_p"; then
            continue
        elif [ "$USER_PKG_MGR" = "brew" ]; then
            _tri_bp=$(map_pkg "$_tri_p" "brew")
            run_cmd brew install "$_tri_bp" || _tri_left="${_tri_left} ${_tri_p}"
        elif [ "$USER_PKG_MGR" = "nix-env" ]; then
            run_cmd nix-env -iA "nixpkgs.${_tri_p}" || _tri_left="${_tri_left} ${_tri_p}"
        else
            _tri_left="${_tri_left} ${_tri_p}"
        fi
    done
    hash -r 2>/dev/null || true
    [ -z "$_tri_left" ]
}

# Check requirement spec: "cmd", "cmd:pkg", "cmd>=ver[:pkg]", or "probe:<name>[:pkg]"
is_req_met() {
    _irm_spec="$1"
    case "$_irm_spec" in
        probe:*)
            _irm_rest="${_irm_spec#probe:}"
            _irm_probe="${_irm_rest%%:*}"
            case "$_irm_probe" in
                py-venv)      (command -v python3 >/dev/null 2>&1 && python3 -c 'import venv, ensurepip' >/dev/null 2>&1) || command -v uv >/dev/null 2>&1 ;;
                py-pip)       command -v python3 >/dev/null 2>&1 && python3 -m pip --version >/dev/null 2>&1 ;;
                py-sqlite)    command -v python3 >/dev/null 2>&1 && python3 -c 'import sqlite3' >/dev/null 2>&1 ;;
                pkg-config)   command -v pkg-config >/dev/null 2>&1 || command -v pkgconf >/dev/null 2>&1 ;;
                systemd-user) command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1 ;;
                fetch)        command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1 ;;
                node)         command -v node >/dev/null 2>&1 || command -v nodejs >/dev/null 2>&1 ;;
                *)            return 1 ;;
            esac
            return $?
            ;;
        *\>=*)
            _irm_left="${_irm_spec%%>=*}"
            _irm_right="${_irm_spec#*>=}"
            _irm_ver="${_irm_right%%:*}"
            command -v "$_irm_left" >/dev/null 2>&1 || return 1
            _irm_actual=$(extract_cmd_version "$_irm_left")
            [ -n "$_irm_actual" ] && version_ge "$_irm_actual" "$_irm_ver"
            return $?
            ;;
        *)
            _irm_cmd="${_irm_spec%%:*}"
            command -v "$_irm_cmd" >/dev/null 2>&1
            return $?
            ;;
    esac
}

req_logical_pkg() {
    _rlp_spec="$1"
    case "$_rlp_spec" in
        probe:*)
            _rlp_rest="${_rlp_spec#probe:}"
            case "$_rlp_rest" in
                *:*) printf '%s' "${_rlp_rest#*:}" ;;
                py-venv)      printf 'python3-venv' ;;
                py-pip)       printf 'python3-pip' ;;
                py-sqlite)    printf 'python3' ;;
                fetch)        printf 'curl' ;;
                node)         printf 'nodejs' ;;
                systemd-user) printf '' ;;
                *)            printf '%s' "$_rlp_rest" ;;
            esac
            ;;
        *\>=*)
            _rlp_right="${_rlp_spec#*>=}"
            case "$_rlp_right" in
                *:*) printf '%s' "${_rlp_right#*:}" ;;
                *)   printf '%s' "${_rlp_spec%%>=*}" ;;
            esac
            ;;
        *:*)
            printf '%s' "${_rlp_spec#*:}" ;;
        *)
            printf '%s' "$_rlp_spec" ;;
    esac
}

ensure_deps() {
    _ed_specs="$1"
    [ -n "$_ed_specs" ] || return 0
    _ed_missing_specs=""
    _ed_missing_logical=""
    _ed_missing_mapped=""

    for _ed_s in $_ed_specs; do
        if ! is_req_met "$_ed_s"; then
            _ed_log=$(req_logical_pkg "$_ed_s")
            _ed_missing_specs="${_ed_missing_specs} ${_ed_s}"
            [ -n "$_ed_log" ] || continue
            _ed_map=$(map_pkg "$_ed_log")
            case " $_ed_missing_logical " in
                *" $_ed_log "*) ;;
                *) _ed_missing_logical="${_ed_missing_logical} $_ed_log" ;;
            esac
            for _ed_p in $_ed_map; do
                case " $_ed_missing_mapped " in
                    *" $_ed_p "*) ;;
                    *) _ed_missing_mapped="${_ed_missing_mapped} $_ed_p" ;;
                esac
            done
        fi
    done

    [ -n "$_ed_missing_specs" ] || return 0
    info "Missing requirements:${_ed_missing_specs}"
    if [ "$DRY_RUN" -eq 1 ]; then
        info "[dry-run] Would install missing packages:${_ed_missing_mapped:- none (runtime probe only)}"
        return 0
    fi
    [ -n "$_ed_missing_mapped" ] || die "Missing runtime requirements cannot be auto-installed:${_ed_missing_specs}"

    if [ "$FORCE_ROOTLESS" -eq 0 ] && { [ "$UID_NUM" -eq 0 ] || [ -n "$PKG_PRIV_CMD" ] || [ "$PKG_MGR" = "brew" ] || [ "$PKG_MGR" = "nix-env" ]; }; then
        # shellcheck disable=SC2086
        if ! pkg_install $_ed_missing_mapped; then
            warn "System package install unavailable or failed; trying user-level fallback..."
            # shellcheck disable=SC2086
            try_rootless_install $_ed_missing_logical || true
        fi
    else
        # shellcheck disable=SC2086
        if ! try_rootless_install $_ed_missing_logical; then
            err "Missing requirements cannot be installed automatically in rootless/unprivileged mode."
            err "Install these packages first (or re-run without --rootless where sudo/doas is available):"
            err "  Debian/Ubuntu : sudo apt-get update && sudo apt-get install -y$(for _x in $_ed_missing_logical; do printf ' %s' "$(map_pkg "$_x" apt-get)"; done)"
            err "  Fedora/RHEL   : sudo dnf install -y$(for _x in $_ed_missing_logical; do printf ' %s' "$(map_pkg "$_x" dnf)"; done)"
            err "  Arch          : sudo pacman -Sy --needed$(for _x in $_ed_missing_logical; do printf ' %s' "$(map_pkg "$_x" pacman)"; done)"
            err "  Alpine        : sudo apk add$(for _x in $_ed_missing_logical; do printf ' %s' "$(map_pkg "$_x" apk)"; done)"
            exit 1
        fi
    fi

    if [ "$DRY_RUN" -eq 0 ]; then
        hash -r 2>/dev/null || true
        for _ed_s in $_ed_missing_specs; do
            is_req_met "$_ed_s" || die "Requirement still unsatisfied after install: $_ed_s"
        done
    fi
}

# --- Preflight Checks (before modifying target dirs) ---
check_writable_target() {
    _cwt_dir="$1"
    [ "$DRY_RUN" -eq 1 ] && return 0
    [ -n "$PRIV_CMD" ] && return 0
    _cwt_probe="$_cwt_dir"
    while [ ! -e "$_cwt_probe" ] && [ "$_cwt_probe" != "/" ]; do
        _cwt_probe=$(dirname "$_cwt_probe")
    done
    [ -w "$_cwt_probe" ] || die "Target path not writable without root: $_cwt_dir (try --user or --prefix ~/.local)"
}

preflight_checks() {
    if [ -n "$SUPPORTED_ARCHES" ]; then
        _pf_ok=0
        for _pf_a in $SUPPORTED_ARCHES; do
            [ "$ARCH" = "$_pf_a" ] && _pf_ok=1
        done
        [ "$_pf_ok" -eq 1 ] || die "Unsupported architecture: $ARCH (supported: $SUPPORTED_ARCHES)"
    fi

    if [ "$MIN_DISK_MB" -gt 0 ] && command -v df >/dev/null 2>&1; then
        _pf_probe="$PREFIX"
        while [ ! -e "$_pf_probe" ] && [ "$_pf_probe" != "/" ]; do
            _pf_probe=$(dirname "$_pf_probe")
        done
        _pf_avail_kb=$(df -Pk "$_pf_probe" 2>/dev/null | awk 'NR==2 {print $4}')
        if [ -n "$_pf_avail_kb" ]; then
            _pf_need_kb=$((MIN_DISK_MB * 1024))
            [ "$_pf_avail_kb" -ge "$_pf_need_kb" ] || die "Insufficient disk space at $_pf_probe (need ${MIN_DISK_MB}MB)"
        fi
    fi

    check_writable_target "$BIN_DIR"
    check_writable_target "$DATA_DIR"
    check_writable_target "$CONF_DIR"
}

# --- Safe Download, SHA-256, Install Helpers, PATH ---
fetch_file() {
    _ff_url="$1"; _ff_dest="$2"
    if command -v curl >/dev/null 2>&1; then
        run_cmd curl -fsSL "$_ff_url" -o "$_ff_dest"
    elif command -v wget >/dev/null 2>&1; then
        run_cmd wget -qO "$_ff_dest" "$_ff_url"
    else
        die "Need curl or wget to download $_ff_url"
    fi
}

verify_sha256() {
    _vs_file="$1"; _vs_expected="$2"
    [ "$DRY_RUN" -eq 1 ] && return 0
    if command -v sha256sum >/dev/null 2>&1; then
        _vs_actual=$(sha256sum "$_vs_file" | awk '{print $1}')
    elif command -v shasum >/dev/null 2>&1; then
        _vs_actual=$(shasum -a 256 "$_vs_file" | awk '{print $1}')
    elif command -v openssl >/dev/null 2>&1; then
        _vs_actual=$(openssl dgst -sha256 "$_vs_file" | awk '{print $NF}')
    else
        die "No sha256 tool found to verify $_vs_file"
    fi
    [ "$_vs_actual" = "$_vs_expected" ] || die "SHA-256 mismatch for $_vs_file (got $_vs_actual, expected $_vs_expected)"
}

install_bin() {
    _ib_src="$1"; _ib_name="$2"
    run_priv mkdir -p "$BIN_DIR"
    if command -v install >/dev/null 2>&1; then
        run_priv install -m 0755 "$_ib_src" "${BIN_DIR}/${_ib_name}"
    else
        run_priv cp "$_ib_src" "${BIN_DIR}/${_ib_name}"
        run_priv chmod 0755 "${BIN_DIR}/${_ib_name}"
    fi
}

create_venv() {
    _cv_dir="$1"
    if command -v uv >/dev/null 2>&1; then
        run_priv uv venv --seed "$_cv_dir"
    else
        run_priv python3 -m venv "$_cv_dir"
    fi
}

ORIG_PATH="${PATH:-}"

ensure_path_hint() {
    case ":${ORIG_PATH}:" in
        *":${BIN_DIR}:"*) return 0 ;;
    esac
    warn "${BIN_DIR} is not in PATH."
    if [ "$MODIFY_PATH" -eq 1 ] && [ "$DRY_RUN" -eq 0 ]; then
        _eph_line="export PATH=\"${BIN_DIR}:\$PATH\""
        for _eph_rc in "$HOME/.profile" "$HOME/.bashrc" "$HOME/.zshrc"; do
            if [ -f "$_eph_rc" ] || [ "$_eph_rc" = "$HOME/.profile" ]; then
                if ! grep -Fq "$BIN_DIR" "$_eph_rc" 2>/dev/null; then
                    printf '\n# Added by %s installer\n%s\n' "$APP_NAME" "$_eph_line" >> "$_eph_rc"
                    info "Added ${BIN_DIR} to ${_eph_rc}"
                fi
            fi
        done
    else
        info "Add it to your shell profile: export PATH=\"${BIN_DIR}:\$PATH\" (or re-run with --modify-path)"
    fi
}

# --- Install / Uninstall Hooks (Customize per project) ---
do_install() {
    TMP_DIR=$(mktemp -d 2>/dev/null || mktemp -d -t "${APP_NAME}.XXXXXX")
    run_priv mkdir -p "$BIN_DIR" "$DATA_DIR" "$CONF_DIR" "$STATE_DIR"
    info "Install steps go here (target: ${BIN_DIR}/${APP_NAME})."
}

do_uninstall() {
    info "Uninstalling ${APP_NAME} from ${PREFIX}..."
    run_priv rm -f "${BIN_DIR}/${APP_NAME}"
    info "Uninstall complete (config preserved at ${CONF_DIR})."
}

main() {
    detect_env
    detect_privileges
    info "Detected: distro=${DISTRO_ID} arch=${ARCH} pkg=${PKG_MGR} user_pkg=${USER_PKG_MGR} init=${INIT_SYS} env=${ENV_KIND} priv=${PRIV_MODE}"
    info "Paths: bin=${BIN_DIR} data=${DATA_DIR} conf=${CONF_DIR}"

    if [ "$UNINSTALL" -eq 1 ]; then
        confirm_prompt "Remove ${APP_NAME} from ${PREFIX}?" || exit 0
        do_uninstall
        return 0
    fi

    confirm_prompt "Install ${APP_NAME} v${APP_VERSION} to ${PREFIX}?" || exit 0
    preflight_checks
    ensure_deps "$REQUIRED_CMDS"
    do_install
    ensure_path_hint
    info "Done."
}

main
