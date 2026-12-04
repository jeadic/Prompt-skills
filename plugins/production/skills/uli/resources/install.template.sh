#!/bin/sh
# Universal Linux Installer (POSIX sh) — generated with ULI
set -eu

APP_NAME="my-app"
APP_VERSION="0.1.0"
REQUIRE_ROOT=0      # 1 = abort if neither root nor sudo/doas; 0 = fallback to ~/.local
REQUIRED_CMDS=""    # Space-separated "cmd" or "cmd:logical_pkg" (e.g. "curl git python3")

DRY_RUN=0
ASSUME_YES=0
UNINSTALL=0
FORCE_USER=0
CUSTOM_PREFIX=""

# --- Console / TTY / Color Detection ---
IS_TTY=0
if [ -t 1 ]; then IS_TTY=1; fi
HAS_STDIN_TTY=0
if [ -t 0 ]; then HAS_STDIN_TTY=1; fi

USE_COLOR=0
if [ "$IS_TTY" -eq 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-dumb}" != "dumb" ]; then
    USE_COLOR=1
fi

log()  { printf '%s\n' "$*"; }
info() { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;34m[info]\033[0m %s\n' "$*"; else printf '[info] %s\n' "$*"; fi; }
warn() { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;33m[warn]\033[0m %s\n' "$*" >&2; else printf '[warn] %s\n' "$*" >&2; fi; }
err()  { if [ "$USE_COLOR" -eq 1 ]; then printf '\033[1;31m[err]\033[0m %s\n' "$*" >&2; else printf '[err] %s\n' "$*" >&2; fi; }
die()  { err "$*"; exit 1; }

# --- Cleanup & Rollback Trap ---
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
  --user          Force unprivileged user-local install (~/.local)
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
        --user)      FORCE_USER=1; shift ;;
        -y|--yes)    ASSUME_YES=1; shift ;;
        --dry-run)   DRY_RUN=1; shift ;;
        --uninstall) UNINSTALL=1; shift ;;
        -v|--version) printf '%s %s\n' "$APP_NAME" "$APP_VERSION"; exit 0 ;;
        -h|--help)   usage; exit 0 ;;
        *)           die "Unknown option: $1 (try --help)" ;;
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
        # Parse safely without sourcing untrusted content
        DISTRO_ID=$(awk -F= '/^ID=/{gsub(/"/,"",$2); print $2; exit}' /etc/os-release)
        DISTRO_LIKE=$(awk -F= '/^ID_LIKE=/{gsub(/"/,"",$2); print $2; exit}' /etc/os-release)
    fi

    PKG_MGR="none"
    for pm in apt-get dnf yum pacman zypper apk xbps-install emerge nix-env brew; do
        if command -v "$pm" >/dev/null 2>&1; then
            PKG_MGR="$pm"; break
        fi
    done

    INIT_SYS="none"
    if [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1; then
        INIT_SYS="systemd"
    elif command -v rc-service >/dev/null 2>&1; then
        INIT_SYS="openrc"
    elif command -v sv >/dev/null 2>&1; then
        INIT_SYS="runit"
    fi

    ENV_KIND="host"
    if [ -f /.dockerenv ] || grep -qaE 'docker|lxc|kubepods' /proc/1/cgroup 2>/dev/null; then
        ENV_KIND="container"
    elif grep -qi 'microsoft' /proc/version 2>/dev/null; then
        ENV_KIND="wsl"
    fi
}

# --- Privilege & Prefix Detection ---
detect_privileges() {
    UID_NUM=$(id -u)
    PRIV_CMD=""
    PRIV_MODE="user"

    if [ "$FORCE_USER" -eq 1 ]; then
        PRIV_MODE="user"
    elif [ "$UID_NUM" -eq 0 ]; then
        PRIV_MODE="root"
    elif command -v sudo >/dev/null 2>&1; then
        if sudo -n true 2>/dev/null || [ "$HAS_STDIN_TTY" -eq 1 ] || [ -r /dev/tty ]; then
            PRIV_CMD="sudo"
            PRIV_MODE="sudo"
        fi
    elif command -v doas >/dev/null 2>&1; then
        PRIV_CMD="doas"
        PRIV_MODE="doas"
    fi

    if [ "$REQUIRE_ROOT" -eq 1 ] && [ "$PRIV_MODE" = "user" ]; then
        die "Root privileges required (run as root or install/configure sudo or doas)."
    fi

    if [ -n "$CUSTOM_PREFIX" ]; then
        PREFIX="$CUSTOM_PREFIX"
    elif [ "$PRIV_MODE" = "user" ]; then
        PREFIX="${HOME}/.local"
    else
        PREFIX="/usr/local"
    fi

    BIN_DIR="${PREFIX}/bin"
    if [ "$PRIV_MODE" = "user" ]; then
        CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/${APP_NAME}"
    else
        CONF_DIR="/etc/${APP_NAME}"
    fi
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

confirm_prompt() {
    msg="$1"
    if [ "$ASSUME_YES" -eq 1 ] || [ -n "${CI:-}" ]; then
        return 0
    fi
    if [ "$HAS_STDIN_TTY" -eq 1 ]; then
        printf '%s [y/N]: ' "$msg"
        read -r ans
    elif [ -r /dev/tty ]; then
        printf '%s [y/N]: ' "$msg" >/dev/tty
        read -r ans </dev/tty
    else
        die "Non-interactive shell without TTY (e.g. curl|sh). Re-run with --yes."
    fi
    case "$ans" in
        y|Y|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

# --- Cross-Distro Package Detection & Installer ---
APT_UPDATED=0

map_pkg() {
    logical="$1"
    case "$logical:$PKG_MGR" in
        sqlite:apt-get|sqlite:dnf|sqlite:yum|sqlite:zypper) printf 'sqlite3' ;;
        python3-venv:apt-get) printf 'python3-venv' ;;
        python3-venv:*)       printf 'python3' ;;
        build:apt-get)        printf 'build-essential' ;;
        build:pacman)         printf 'base-devel' ;;
        build:apk)            printf 'build-base' ;;
        build:dnf|build:yum)  printf 'gcc make' ;;
        *)                    printf '%s' "$logical" ;;
    esac
}

pkg_install() {
    [ "$#" -gt 0 ] || return 0
    if [ "$PRIV_MODE" = "user" ] && [ "$PKG_MGR" != "brew" ]; then
        die "Missing packages ($*) require root/sudo/doas to install."
    fi
    info "Installing missing packages ($PKG_MGR): $*"
    case "$PKG_MGR" in
        apt-get)
            if [ "$APT_UPDATED" -eq 0 ]; then
                run_priv env DEBIAN_FRONTEND=noninteractive apt-get update -qq
                APT_UPDATED=1
            fi
            run_priv env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$@" ;;
        dnf)          run_priv dnf install -y -q "$@" ;;
        yum)          run_priv yum install -y -q "$@" ;;
        pacman)       run_priv pacman -Sy --noconfirm --needed "$@" ;;
        zypper)       run_priv zypper --non-interactive install -y "$@" ;;
        apk)          run_priv apk add --no-cache "$@" ;;
        xbps-install) run_priv xbps-install -Sy "$@" ;;
        brew)         run_cmd brew install "$@" ;;
        *)            die "No supported package manager found to install: $*" ;;
    esac
}

# Check each "cmd" or "cmd:logical_pkg"; install only what is missing and re-verify
ensure_deps() {
    spec_list="$1"
    [ -n "$spec_list" ] || return 0
    missing_pkgs=""
    missing_cmds=""

    for spec in $spec_list; do
        cmd_name="${spec%%:*}"
        logical_pkg="${spec#*:}"
        [ "$logical_pkg" != "$spec" ] || logical_pkg="$cmd_name"
        if ! command -v "$cmd_name" >/dev/null 2>&1; then
            mapped=$(map_pkg "$logical_pkg")
            missing_cmds="${missing_cmds} ${cmd_name}"
            for p in $mapped; do
                case " $missing_pkgs " in
                    *" $p "*) ;;
                    *) missing_pkgs="${missing_pkgs} $p" ;;
                esac
            done
        fi
    done

    [ -n "$missing_pkgs" ] || return 0
    info "Missing dependencies:${missing_cmds}"
    # shellcheck disable=SC2086
    pkg_install $missing_pkgs

    if [ "$DRY_RUN" -eq 0 ]; then
        for cmd_name in $missing_cmds; do
            command -v "$cmd_name" >/dev/null 2>&1 || die "Dependency still missing after install: $cmd_name"
        done
    fi
}

# --- Safe Download + SHA-256 Check ---
fetch_file() {
    url="$1"; dest="$2"
    if command -v curl >/dev/null 2>&1; then
        run_cmd curl -fsSL "$url" -o "$dest"
    elif command -v wget >/dev/null 2>&1; then
        run_cmd wget -qO "$dest" "$url"
    else
        die "Need curl or wget to download $url"
    fi
}

verify_sha256() {
    file="$1"; expected="$2"
    [ "$DRY_RUN" -eq 1 ] && return 0
    if command -v sha256sum >/dev/null 2>&1; then
        actual=$(sha256sum "$file" | awk '{print $1}')
    elif command -v shasum >/dev/null 2>&1; then
        actual=$(shasum -a 256 "$file" | awk '{print $1}')
    elif command -v openssl >/dev/null 2>&1; then
        actual=$(openssl dgst -sha256 "$file" | awk '{print $NF}')
    else
        die "No sha256 tool found to verify $file"
    fi
    [ "$actual" = "$expected" ] || die "SHA-256 mismatch for $file (got $actual, expected $expected)"
}

# --- Install / Uninstall Hooks (Customize per project) ---
do_install() {
    TMP_DIR=$(mktemp -d 2>/dev/null || mktemp -d -t "${APP_NAME}.XXXXXX")
    run_priv mkdir -p "$BIN_DIR" "$CONF_DIR"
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
    info "Detected: distro=${DISTRO_ID} arch=${ARCH} pkg=${PKG_MGR} init=${INIT_SYS} env=${ENV_KIND} priv=${PRIV_MODE} shell=${SHELL:-sh}"
    info "Paths: prefix=${PREFIX} bin=${BIN_DIR} conf=${CONF_DIR}"

    if [ "$UNINSTALL" -eq 1 ]; then
        confirm_prompt "Remove ${APP_NAME} from ${PREFIX}?" || exit 0
        do_uninstall
        return 0
    fi

    confirm_prompt "Install ${APP_NAME} v${APP_VERSION} to ${PREFIX}?" || exit 0
    ensure_deps "$REQUIRED_CMDS"
    do_install
    info "Done. Ensure ${BIN_DIR} is in PATH."
}

main
