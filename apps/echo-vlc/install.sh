#!/usr/bin/env bash
# Explicit user-local install; no system-wide pip or silent upgrade.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source ./runtime.sh
normal_user
apply=0; system=0; upgrade=0
while (( $# )); do
    case $1 in
        --dry-run) apply=0;;
        --apply) apply=1;;
        --system) system=1;;
        --upgrade) upgrade=1;;
        -h|--help)
            echo "Használat: $0 [--dry-run|--apply] [--system] [--upgrade]"
            echo "Alapértelmezés: előnézet. --system csak Arch/EndeavourOS csomagokra."
            exit;;
        *) die "Ismeretlen kapcsoló: $1";;
    esac
    shift
done
native=(python vlc vlc-plugins-all ffmpeg deno)
if (( system )); then
    arch_host && command -v pacman >/dev/null || die "--system csak Arch/EndeavourOS alatt támogatott."
    catalog=$(pacman -Slq) || die "Nem olvasható a helyi csomagadatbázis."
    for pkg in "${native[@]}"; do grep -Fxq -- "$pkg" <<< "$catalog" || die "Hiányzó tárolós csomag: $pkg"; done
    printf 'Rendszercsomagok terve:'; printf ' %q' sudo pacman -Syu --needed -- "${native[@]}"; printf '\n'
else
    echo "Rendszercsomagok: VLC/libVLC és megfelelő pluginok, FFmpeg, Deno, Python 3 + venv."
fi
if [[ -L .venv || ( -e .venv && ! -d .venv ) ]]; then die "Nem biztonságos .venv útvonal."; fi
if [[ -d .venv ]]; then
    venv_python || die "Érvénytelen vagy régi .venv. Mentés után nevezd át, majd futtasd újra."
else
    echo 'Terv: python3 -m venv .venv'
fi
pip_args=(install -r requirements.txt)
(( ! upgrade )) || pip_args+=(--upgrade)
printf 'Terv: .venv/bin/python -m pip'; printf ' %q' "${pip_args[@]}"; printf '\n'
echo "Terv: függőség-ellenőrzés és felhasználói menüindító."
(( apply )) || { echo "Előnézet: nem történt telepítés vagy fájlírás."; exit; }
if (( system )); then sudo pacman -Syu --needed -- "${native[@]}"; fi
command -v python3 >/dev/null || die "Python 3 hiányzik."
native_check || die "Telepítsd a hiányzó rendszerfüggőségeket."
if [[ ! -d .venv ]]; then python3 -m venv .venv; fi
venv_python || die "A virtuális környezet nem használható."
.venv/bin/python -m pip "${pip_args[@]}"
python_check || die "A Python vagy libVLC függőség-ellenőrzése meghiúsult."
python3 -B desktop_entry.py
echo "Kész. Indítás: bash start.sh"
