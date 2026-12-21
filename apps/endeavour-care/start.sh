#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
die() { printf 'Hiba: %s\n' "$*" >&2; exit 1; }
(( EUID != 0 )) || die "Ne futtasd rootként!"
case ${1:-} in
    --help|-h) echo "Használat: $0 [--check|--install]"; exit;;
    --check|--install|'') [[ $# -le 1 ]] || die "Túl sok argumentum.";;
    *) die "Ismeretlen kapcsoló: $1";;
esac
[[ -r /etc/os-release ]] || die "Nem azonosítható a rendszer."
source /etc/os-release
[[ ${ID:-} == arch || ${ID:-} == endeavouros || " ${ID_LIKE:-} " == *" arch "* ]] || die "Az Endeavour Care Arch/EndeavourOS rendszerre készült."
if [[ ${1:-} == --install ]]; then
    command -v pacman >/dev/null || die "Pacman nem található."
    packages=(python pyside6 pacman-contrib polkit util-linux procps-ng coreutils findutils systemd)
    catalog=$(pacman -Slq) || die "Nem olvasható a helyi csomagadatbázis."
    for pkg in "${packages[@]}"; do grep -Fxq -- "$pkg" <<< "$catalog" || die "Hiányzó csomag: $pkg"; done
    printf 'Terv:'; printf ' %q' sudo pacman -Syu --needed -- "${packages[@]}"; printf '\n'
    sudo pacman -Syu --needed -- "${packages[@]}"
fi
# Use Arch's system Python with its matching packaged Qt binding, never system-wide pip.
/usr/bin/python -B -c 'from PySide6 import QtWidgets' || die "PySide6 hiányzik. Indítsd: bash start.sh --install"
for cmd in pacman pacman-conf paccache pkexec findmnt ps du find journalctl systemd-tmpfiles systemctl lsblk pacdiff; do
    command -v "$cmd" >/dev/null || die "Hiányzó parancs: $cmd. Indítsd: bash start.sh --install"
done
if [[ ${1:-} == --check || ${1:-} == --install ]]; then
    echo "Függőség-ellenőrzés sikeres. A Polkit ügynök és a grafikus munkamenet éles tesztet igényel."
    exit 0
fi
exec /usr/bin/python -B app.py
