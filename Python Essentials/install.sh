#!/usr/bin/env bash
# Keiko Linux Lab - TF Python Essentials. No system-wide pip.
set -Eeuo pipefail

info() { printf '%s\n' "$*"; }
die() { printf 'Hiba: %s\n' "$*" >&2; exit 1; }
show_command() { printf '  '; printf '%q ' "$@"; printf '\n'; }

usage() {
    cat <<'HELP'
Python Essentials - Túlélők Földje
Használat: ./install.sh [--dry-run | --apply | --check] [kapcsolók]

  --dry-run       Csak tervet mutat (alapértelmezés).
  --apply         Telepítés/frissítés a kiválasztott venv környezetbe.
  --check         Telepítés nélkül ellenőrzi a csomagokat.
  --system        --apply mellett: natív Linux-csomagok telepítése sudo-val.
                  Arch/EndeavourOS: teljes pacman -Syu tranzakció.
  --no-browser    Nem tölti le a Playwright Chromiumot, és nem ellenőrzi.
  --upgrade       --apply mellett: a meglévő Python-csomagokat is frissíti.
  --python PATH   Egy már telepített CPython interpreter (3.10-3.15).
  --venv PATH     A közös környezet helyett megadott venv (pl. app/.venv).
  --help          Súgó.

Az alapértelmezett telepítés a felhasználó saját venv-jét használja.
Sem alkalmazásforrást, sem meglévő adatbázist nem módosít.
HELP
}

# Classify distributions by their primary ID and ID_LIKE tokens.
distro_family() {
    local id="${1,,}" like=" ${2,,} "
    case "$id" in
        nixos) printf 'nixos\n'; return ;;
        arch|endeavouros|manjaro|garuda|cachyos) printf 'arch\n'; return ;;
        debian|ubuntu|linuxmint|pop|elementary|zorin) printf 'debian\n'; return ;;
        fedora|rhel|centos|rocky|almalinux) printf 'fedora\n'; return ;;
    esac
    case "$like" in
        *' arch '*) printf 'arch\n' ;;
        *' debian '*|*' ubuntu '*) printf 'debian\n' ;;
        *' fedora '*|*' rhel '*) printf 'fedora\n' ;;
        *) printf 'other\n' ;;
    esac
}

# Common Qt xcb, QtWebEngine, Tk and browser libraries. Native package names
# differ; do not install distribution Python GUI bindings into the venv.
native_packages() {
    case "$1" in
        arch)
            printf '%s\n' python python-pip tk xcb-util-cursor xcb-util-wm \
                xcb-util-keysyms xcb-util-image xcb-util-renderutil \
                libxkbcommon-x11 libglvnd mesa fontconfig freetype2 dbus \
                nss nspr alsa-lib gtk3 at-spi2-core cairo pango libcups \
                libxcomposite libxdamage libxrandr libxi libxtst libxfixes \
                libxrender libxext libx11 libxcb libdrm libxss libxshmfence \
                libpulse wayland ttf-dejavu
            ;;
        debian)
            printf '%s\n' python3 python3-venv python3-pip python3-tk \
                libgl1 libegl1 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
                libxcb-image0 libxcb-render-util0 libxcb-xkb1 libxkbcommon-x11-0 \
                libfontconfig1 libdbus-1-3 libnss3 libnspr4 libxcomposite1 \
                libxdamage1 libxrandr2 libxi6 libxtst6 libxfixes3 libxrender1 \
                libxext6 libx11-6 libdrm2 libxss1 libxshmfence1 \
                libwayland-client0 libwayland-cursor0 fonts-dejavu-core libpulse0
            ;;
        fedora)
            printf '%s\n' python3 python3-pip python3-tkinter libglvnd-glx \
                libglvnd-egl libxcb xcb-util-cursor xcb-util-wm xcb-util-keysyms \
                xcb-util-image xcb-util-renderutil libxkbcommon-x11 fontconfig \
                dbus-libs nss nspr alsa-lib gtk3 at-spi2-core cairo pango cups-libs \
                libXcomposite libXdamage libXrandr libXi libXtst libXfixes \
                libXrender libXext libX11 libdrm libXScrnSaver libxshmfence \
                pulseaudio-libs libwayland-client dejavu-sans-fonts
            ;;
        *) return 1 ;;
    esac
}

# Debian 12 and Ubuntu 22.04 use older names; Debian 13 and Ubuntu
# 24.04+ have t64 transitions. Resolve after apt-get update.
apt_choice() {
    local data
    data=$(apt-cache show "$1" 2>/dev/null) || data=""
    if [[ "$data" == *"Package: $1"$'\n'* || "$data" == "Package: $1" ]]; then
        printf '%s\n' "$1"
    else
        printf '%s\n' "$2"
    fi
}

native_plan() {
    local family=$1
    local -a packages=()
    mapfile -t packages < <(native_packages "$family")
    case "$family" in
        arch)
            info 'FIGYELEM: az Arch-alapú rendszer teljes frissítést is kap.'
            show_command sudo pacman -Syu --needed "${packages[@]}"
            ;;
        debian)
            show_command sudo apt-get update
            show_command sudo apt-get install "${packages[@]}"
            info '  + libasound2(t64), libgtk-3-0(t64), libcups2(t64) a tároló szerint'
            ;;
        fedora) show_command sudo dnf install "${packages[@]}" ;;
        *) info '  A natív függőségeket kézzel kell előkészíteni.' ;;
    esac
}

install_native() {
    local family=$1
    local -a packages=()
    mapfile -t packages < <(native_packages "$family")
    command -v sudo >/dev/null || die 'A rendszerfüggőségekhez sudo szükséges.'
    case "$family" in
        arch)
            command -v pacman >/dev/null || die 'pacman hiányzik.'
            sudo pacman -Syu --needed "${packages[@]}"
            ;;
        debian)
            command -v apt-get >/dev/null && command -v apt-cache >/dev/null || die 'APT hiányzik.'
            sudo apt-get update
            packages+=("$(apt_choice libasound2t64 libasound2)"
                       "$(apt_choice libgtk-3-0t64 libgtk-3-0)"
                       "$(apt_choice libcups2t64 libcups2)")
            sudo apt-get install "${packages[@]}"
            ;;
        fedora)
            command -v dnf >/dev/null || die 'dnf hiányzik.'
            sudo dnf install "${packages[@]}"
            ;;
        *) die 'Ehhez a disztróhoz nincs automatikus natív telepítés; lásd README.md.' ;;
    esac
}

# Print the requested base CPython major.minor, and reject active virtualenvs
# or unsupported interpreter versions instead of silently using the wrong pip.
base_version() {
    "$1" -I -c 'import sys
if sys.implementation.name != "cpython" or not (3, 10) <= sys.version_info[:2] < (3, 16):
    raise SystemExit("CPython 3.10-3.15 required")
if sys.prefix != sys.base_prefix:
    raise SystemExit("Select a base interpreter, not a virtual environment")
print(".".join(map(str, sys.version_info[:2])))'
}

# Require a normal, owned, isolated venv. Reject stale ABI after Python upgrade.
validate_venv() {
    local target=$1 expected=${2:-}
    [[ -d "$target" && -O "$target" && ! -L "$target" && -f "$target/pyvenv.cfg" &&
       -x "$target/bin/python" ]] || return 1
    "$target/bin/python" -I -c 'import pathlib,re,sys
target=pathlib.Path(sys.argv[1]).resolve()
expected=sys.argv[2]
cfg=(target/"pyvenv.cfg").read_text(encoding="utf-8")
version=".".join(map(str,sys.version_info[:2]))
declared=re.search(r"(?im)^version\s*=\s*(\d+\.\d+)(?:\.\d+)?\s*$",cfg)
isolated=re.search(r"(?im)^include-system-site-packages\s*=\s*false\s*$",cfg)
if (sys.prefix == sys.base_prefix or pathlib.Path(sys.prefix).resolve()!=target
    or not isolated or not declared or declared.group(1)!=version
    or sys.implementation.name!="cpython" or not (3,10)<=sys.version_info[:2]<(3,16)
    or (expected and version!=expected)):
    raise SystemExit(1)
' "$target" "$expected"
}

main() {
    local mode=dry-run mode_set=0 system=0 browser=1 upgrade=0
    local python_command=python3
    local raw_venv="${XDG_DATA_HOME:-$HOME/.local/share}/keiko-linux-lab/tf-python/.venv"
    local here family os_id=unknown os_like="" venv base py
    local -a args=() check_args=()
    here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
    while (( $# )); do
        case "$1" in
            --dry-run|--apply|--check)
                (( mode_set == 0 )) || die 'Egyszerre csak egy üzemmód választható.'
                mode=${1#--}; mode_set=1 ;;
            --system) system=1 ;;
            --no-browser) browser=0 ;;
            --upgrade) upgrade=1 ;;
            --python)
                (( $# >= 2 )) && [[ -n "$2" && "$2" != --* ]] || die 'A --python értéke hiányzik.'
                python_command=$2; shift ;;
            --venv)
                (( $# >= 2 )) && [[ -n "$2" && "$2" != --* ]] || die 'A --venv értéke hiányzik.'
                raw_venv=$2; shift ;;
            --help|-h) usage; return 0 ;;
            *) die "Ismeretlen kapcsoló: $1" ;;
        esac
        shift
    done
    [[ "$(uname -s)" == Linux ]] || die 'Ez a telepítő Linuxra készült.'
    [[ "$mode" != check || ( "$system" == 0 && "$upgrade" == 0 ) ]] ||
        die 'A --check nem végezhet telepítést vagy frissítést.'
    while [[ "$raw_venv" != / && "$raw_venv" == */ ]]; do raw_venv=${raw_venv%/}; done
    [[ ! -L "$raw_venv" ]] || die 'A venv célja nem lehet szimbolikus link.'
    venv=$(realpath -m -- "$raw_venv") || die 'Érvénytelen venv útvonal.'
    [[ "$venv" != / && "$venv" != "$HOME" ]] || die 'Válassz külön venv könyvtárat.'
    [[ -f "$here/requirements.txt" && -f "$here/check.py" ]] || die 'Hiányos Python Essentials könyvtár.'
    # /etc/os-release is the operating system's standard trusted identification file.
    if [[ -r /etc/os-release ]]; then
        # shellcheck source=/dev/null
        . /etc/os-release
        os_id=${ID:-unknown}; os_like=${ID_LIKE:-}
    fi
    family=$(distro_family "$os_id" "$os_like")
    info "Disztribúció: $os_id ($family)"
    info "Virtuális környezet: $venv"
    info "Python interpreter: $python_command"
    (( browser )) && check_args+=(--browser)
    if [[ "$mode" == dry-run ]]; then
        info 'ELŐNÉZET - egyetlen fájl vagy csomag sem módosul.'
        if (( system )); then native_plan "$family"; else
            info 'Rendszercsomagok automatikus telepítése: ki (tervhez: --system).'
        fi
        if [[ "$family" == nixos ]]; then
            info 'NixOS: külön deklaratív környezet szükséges, lásd README.md.'
        fi
        show_command "$python_command" -m venv "$venv"
        info "  pip: $here/requirements.txt (kizárólag a venv-ben)"
        (( upgrade )) && info '  Meglévő csomagok frissítése: igen'
        if (( browser )); then
            (( system )) && [[ "$family" == debian ]] && info '  Playwright natív Chromium-függőségek: install-deps chromium (sudo-t kérhet).'
            info '  Playwright saját Chromium: letöltés szükség esetén'
        else info '  Chromium letöltés: ki'; fi
        info '  pip check + import-ellenőrzés'
        return 0
    fi
    (( EUID != 0 )) || die 'Ne futtasd sudo-val vagy rootként! Csak a --system csomagkezelője kérhet sudo-t.'
    if [[ "$mode" == check ]]; then
        validate_venv "$venv" || die 'A venv hiányzik, nem elkülönített, más felhasználóé vagy elavult.'
        PIP_CONFIG_FILE=/dev/null "$venv/bin/python" -Im pip --isolated --require-virtualenv check
        "$venv/bin/python" -I "$here/check.py" "${check_args[@]}"
        return
    fi
    [[ "$family" != nixos ]] || die 'NixOS-on deklaratív Python környezetet használj; lásd README.md.'
    if [[ -e "$venv" ]]; then
        validate_venv "$venv" || die 'A cél nem érvényes elkülönített venv. Nem törlöm vagy írom felül. Nevezd át, vagy adj meg másik célt.'
    fi
    if (( system )); then
        info 'Rendszerfüggőségek telepítése (a csomagkezelő jóváhagyást kérhet)...'
        install_native "$family"
    fi
    command -v -- "$python_command" >/dev/null || die 'A Python hiányzik. Futtasd a --dry-run --system előnézetet.'
    base=$(base_version "$python_command") || die 'Használj támogatott, telepített alap CPython interpretert (--python).'
    if [[ ! -e "$venv" ]]; then
        info 'Új, elkülönített Python-környezet létrehozása...'
        "$python_command" -I -m venv "$venv" || die 'A venv létrehozása nem sikerült. Ellenőrizd a venv/ensurepip csomagokat; a részleges könyvtárat nem törlöm.'
    fi
    validate_venv "$venv" "$base" || die 'A kiválasztott venv nem egyezik az interpreterrel. Hozz létre egy új környezetet másik útvonalon.'
    py="$venv/bin/python"
    PIP_CONFIG_FILE=/dev/null "$py" -Im pip --isolated --require-virtualenv --version >/dev/null 2>&1 ||
        die 'A venv pip modulja hiányzik. Hozz létre új venv-et a megfelelő venv/ensurepip támogatással.'
    # Keep compiled wheels binary-only instead of unexpectedly invoking a full
    # Qt/scientific build on a rolling-release Python ABI. odfpy is pure Python
    # but publishes source distributions only; that is the explicit exception.
    args=(install --disable-pip-version-check --only-binary=:all: --no-binary=odfpy)
    (( upgrade )) && args+=(--upgrade)
    info 'Python-csomagok telepítése a venv-be...'
    PIP_CONFIG_FILE=/dev/null "$py" -Im pip --isolated --require-virtualenv "${args[@]}" -r "$here/requirements.txt" ||
        die 'A pip telepítés meghiúsult. Ellenőrizd a hálózatot és az adott Python-verzióhoz elérhető wheel-eket (pl. --python /usr/bin/python3.12, ha telepítve van).'
    if (( browser )); then
        if (( system )) && [[ "$family" == debian ]]; then
            info 'A Playwright Chromium natív függőségeinek telepítése...'
            "$py" -Im playwright install-deps chromium
        elif [[ "$family" != debian ]]; then
            info 'Megjegyzés: a Playwright ezen a disztrócsaládon nem feltétlenül hivatalosan támogatott.'
        fi
        info 'Playwright Chromium telepítése vagy ellenőrzése...'
        "$py" -Im playwright install chromium
    fi
    info 'Csomagkonzisztencia és importok ellenőrzése...'
    PIP_CONFIG_FILE=/dev/null "$py" -Im pip --isolated --require-virtualenv check
    "$py" -I "$here/check.py" "${check_args[@]}"
    info 'Sikeres függőség-ellenőrzés. A tényleges grafikus alkalmazásindítást külön próbáld ki.'
    printf 'Aktiválás: source %q\n' "$venv/bin/activate"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
