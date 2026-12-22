#!/usr/bin/env bash
# Quick Start bootstrap: a fresh Arch installation may not contain Python yet.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    cat <<'HELP'
Keiko Linux Lab Quick Start 1.0.2
  ./install.sh             Interaktív telepítés / folytatás
  ./install.sh --dry-run   Interaktív, írásmentes terv (Python 3 szükséges)
  ./install.sh --resume    A legutóbbi félbehagyott telepítés folytatása
  ./install.sh --retry-skipped  Kihagyott/elhalasztott és korábban nem választott opcionális lépések
  ./install.sh --new       Új terv készítése, a korábbi naplók megtartásával
Normál felhasználóként futtasd, ne sudo-val.
HELP
    exit 0
fi
if (( $# > 1 )); then echo 'Hiba: túl sok argumentum.' >&2; exit 2; fi
case ${1:-} in ''|--dry-run|--resume|--retry-skipped|--new) ;; *) echo 'Hiba: ismeretlen kapcsoló.' >&2; exit 2;; esac
(( EUID != 0 )) || { echo 'Hiba: normál felhasználóként indítsd, ne rootként!' >&2; exit 1; }
[[ -t 0 && -t 1 ]] || { echo 'Hiba: interaktív terminál szükséges.' >&2; exit 1; }
[[ -r /etc/os-release ]] || { echo 'Hiba: ismeretlen rendszer.' >&2; exit 1; }
source /etc/os-release
[[ ${ID:-} == arch || ${ID:-} == endeavouros ]] || { echo 'Hiba: csak Arch Linux és EndeavourOS támogatott.' >&2; exit 1; }
command -v pacman >/dev/null && command -v git >/dev/null || { echo 'Hiba: pacman és git szükséges.' >&2; exit 1; }
[[ -f "$here/quick_start.py" && -f "$here/../installers/keiko-endeavouros/install.sh" ]] || { echo 'Hiba: hiányos Keiko Linux Lab repó.' >&2; exit 1; }
if [[ ${1:-} != --dry-run ]]; then
    command -v sudo >/dev/null || {
        echo 'A sudo hiányzik. Rootként (su -) telepítsd: pacman -Syu sudo'
        echo 'A visudo segítségével engedélyezd a normál felhasználód jogosultságát, majd lépj vissza.'
        exit 1
    }
fi
if ! /usr/bin/python3 -B -c 'import sys; assert sys.version_info >= (3, 10)' >/dev/null 2>&1; then
    if [[ ${1:-} == --dry-run ]]; then
        echo 'Az írásmentes tervhez Python 3.10+ szükséges. A --dry-run nem telepít semmit.'
        echo 'Az interaktív indítás felajánlja a következőt: sudo pacman -Syu --needed python'
        exit 1
    fi
    echo 'A Quick Start segédprogramjához Python szükséges.'
    echo 'Terv: sudo pacman -Syu --needed python'
    echo 'Ez teljes rendszerfrissítést is végez. Ellenőrizd az Arch híreit és a csomagkezelő kérdéseit.'
    read -r -p 'Telepíthetem a Pythont? [i/N] ' answer
    [[ ${answer,,} == i || ${answer,,} == igen ]] || exit 0
    sudo pacman -Syu --needed python
    echo 'A Python telepítve. Ha a kernel/frissítés miatt újraindítás szükséges, állj meg itt.'
    read -r -p 'Folytassuk a Quick Startot? [I/n] ' answer
    [[ -z $answer || ${answer,,} == i || ${answer,,} == igen ]] || exit 0
fi
exec /usr/bin/python3 -B "$here/quick_start.py" "$@"
