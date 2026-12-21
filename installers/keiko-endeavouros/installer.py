#!/usr/bin/env python3
"""Preview-first post-install setup using the canonical EndeavourOS profile."""
import argparse
from dataclasses import dataclass
import os
import platform
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

from common import (ROOT, REPO, PACKAGE, UNIT, atomic_bytes, fail, private_dir,
                    read_names, require, run, safe_path, select_inventory,
                    state_root, user_only)

PROFILE = REPO / "distros/endeavouros"
CONFIG_DIRS = ("i3", "conky", "rofi", "picom", "fastfetch", "keiko-lab",
               "dunst", "gtk-3.0", "gtk-4.0", "nano")
HOME_FILES = ("weather.sh", "abhet.sh", "orarend.sh", "szenteste.sh",
              "calendar-status.py")
PROTECTED = (".config/keiko-installer/weather.env",)


@dataclass
class Entry:
    source: Path
    dest: Path
    mode: int
    action: str


def desktop_plan(home, replace):
    home = safe_path(home)
    if not home.is_dir():
        fail(f"Hiányzó home: {home}")
    config = os.environ.get("XDG_CONFIG_HOME")
    if config and Path(config) != home / ".config":
        fail("A profil alapértelmezett ~/.config útvonalat igényel.")
    pairs = []
    manifest = safe_path(ROOT / "config/desktop-files.txt")
    for line in manifest.read_text(encoding="utf-8").splitlines():
        value = line.partition("#")[0].strip()
        if not value:
            continue
        relative = Path(value)
        if (relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2
                or relative.parts[0] not in CONFIG_DIRS
                or relative.name in {"session.env", "90-local.conf", "schedule.json", "weather.env", ".owm-key"}
                or relative.parts[-2:] == ("openweather", "config")):
            fail(f"Érvénytelen desktop manifest: {value}")
        pairs.append((PROFILE / relative, Path(".config") / relative))
    pairs.extend((PROFILE / name, Path(name)) for name in HOME_FILES)
    pairs.extend([
        (PROFILE / ".bashrc", Path(".config/keiko-lab/bashrc.example")),
        (PROFILE / "xfce4 terminal/dark.conf", Path(".local/share/xfce4/terminal/colorschemes/midnight-graphite.theme")),
        (ROOT / "config/weather.env.example", Path(PROTECTED[0])),
    ])
    entries = []
    for source, rel in pairs:
        source = safe_path(source)
        if not source.is_file():
            fail(f"Hiányzó forrás: {source}")
        dest = safe_path(home / rel)
        mode = 0o600 if str(rel) in PROTECTED else (0o755 if source.stat().st_mode & 0o111 else 0o644)
        if dest.exists():
            if not dest.is_file():
                fail(f"Nem szabályos célfájl: {dest}")
            if str(rel) in PROTECTED:
                action = "KEEP"
            elif source.read_bytes() == dest.read_bytes() and stat.S_IMODE(dest.stat().st_mode) == mode:
                action = "SAME"
            else:
                action = "REPLACE" if replace else "KEEP"
        else:
            action = "CREATE"
        entries.append(Entry(source, dest, mode, action))
    return entries


def apply_desktop(entries, home):
    replacements = [e for e in entries if e.action == "REPLACE"]
    backup = None
    if replacements:
        base = private_dir(state_root())
        parent = private_dir(base / "backups")
        backup = Path(tempfile.mkdtemp(prefix="desktop-", dir=parent))
        # Back up all replaced files before making any change.
        for entry in replacements:
            dest = safe_path(entry.dest)
            if not dest.is_file():
                fail(f"A célfájl megváltozott: {dest}")
            target = backup / dest.relative_to(home)
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            shutil.copy2(dest, target, follow_symlinks=False)
        print(f"Biztonsági mentés: {backup}", flush=True)
    for entry in entries:
        if entry.action not in {"CREATE", "REPLACE"}:
            continue
        dest = safe_path(entry.dest)
        if entry.action == "CREATE" and dest.exists():
            fail(f"A célfájl közben létrejött: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        atomic_bytes(dest, entry.source.read_bytes(), entry.mode)
    print("A felhasználói konfigurációk másolása befejeződött.")


def package_plan(folder, skip_missing):
    require("pacman")
    catalog = set(run("pacman", "-Slq", capture=True).stdout.splitlines())
    if not catalog:
        fail("Üres helyi Pacman-adatbázis; ellenőrizd a tárolókat.")
    wanted = read_names(folder / "repo-explicit.txt", PACKAGE)
    if not wanted:
        fail("Üres csomaglista.")
    missing = [p for p in wanted if p not in catalog]
    available = [p for p in wanted if p in catalog]
    print(f"Csomagok: {len(wanted)}, helyi tárolóban elérhető: {len(available)}")
    if missing:
        print("Hiányzik: " + ", ".join(missing))
        if not skip_missing:
            fail("A csomaglistát ellenőrizni kell; nem indult csomagtelepítés.")
    if not available:
        fail("Nincs telepíthető csomag.")
    cmd = ["sudo", "pacman", "-Syu", "--needed", "--", *available]
    print("Terv:", shlex.join(cmd))
    return cmd


def service_plan(folder, requested_system, requested_user):
    commands = []
    for scope, requested in (("system", requested_system), ("user", requested_user)):
        allowed = read_names(folder / f"services-{scope}.txt", UNIT)
        print(f"Áttekintendő {scope} egységek: " + (", ".join(allowed) or "(nincs)"))
        for unit in dict.fromkeys(requested):
            if (unit not in allowed or "@." in unit or unit.startswith("keiko-inventory.")
                    or not UNIT.fullmatch(unit)):
                fail(f"Nem választható {scope} egység: {unit}")
            command = (["sudo", "systemctl", "enable"] if scope == "system"
                       else ["systemctl", "--user", "enable"]) + [unit]
            commands.append(command)
            print("Terv:", shlex.join(command))
    return commands


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("full", "desktop", "apps"), nargs="?", default="full")
    exclusive = parser.add_mutually_exclusive_group()
    exclusive.add_argument("--dry-run", action="store_true", help="Csak előnézet (alapértelmezett).")
    exclusive.add_argument("--apply", action="store_true", help="A terv tényleges végrehajtása.")
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--replace", action="store_true", help="Eltérő dotfile-ok cseréje privát mentés után.")
    policy.add_argument("--keep-existing", action="store_true", help="Eltérő dotfile-ok tudatos megtartása (vegyes profil).")
    parser.add_argument("--inventory", type=Path, help="Kifejezetten választott leltár vagy snapshot könyvtára.")
    parser.add_argument("--skip-missing", action="store_true", help="Hiányzó tárolós csomagok tudatos kihagyása.")
    parser.add_argument("--enable-system", action="append", default=[], metavar="UNIT")
    parser.add_argument("--enable-user", action="append", default=[], metavar="UNIT")
    args = parser.parse_args()
    user_only()
    if args.mode != "full" and (args.enable_system or args.enable_user):
        fail("Szolgáltatások csak full módban választhatók.")
    if args.mode == "apps" and (args.replace or args.keep_existing):
        fail("--replace csak desktop vagy full módban használható.")
    if args.mode == "desktop" and (args.inventory or args.skip_missing):
        fail("Leltár és csomagválasztás csak full vagy apps módban használható.")
    home = Path.home()
    entries = desktop_plan(home, args.replace) if args.mode != "apps" else []
    commands = []
    if args.mode != "desktop":
        system = platform.freedesktop_os_release()
        if system.get("ID") not in {"arch", "endeavouros"} and "arch" not in system.get("ID_LIKE", "").split():
            fail("A csomagtelepítés Arch/EndeavourOS rendszerre készült.")
        folder = select_inventory(args.inventory or (ROOT / "packages"))
        print(f"Leltár: {folder}")
        commands.append(package_plan(folder, args.skip_missing))
        foreign = read_names(folder / "aur-optional.txt", PACKAGE)
        print("Külső csomagok (csak manuális ellenőrzésre): " + (", ".join(foreign) or "(nincs)"))
        if args.mode == "full":
            commands.extend(service_plan(folder, args.enable_system, args.enable_user))
    for entry in entries:
        print(f"{entry.action:7} {entry.dest.relative_to(home)}")
    if not args.apply:
        print("Előnézet: nem történt telepítés, fájlírás vagy szolgáltatásmódosítás.")
        return
    conflicts = [e for e in entries if e.action == "KEEP"
                 and str(e.dest.relative_to(home)) not in PROTECTED]
    if conflicts and not args.keep_existing:
        fail("Eltérő fájlok: ellenőrizd a tervet, válassz --replace vagy --keep-existing opciót.")
    if commands:
        require("sudo")
        if args.enable_system or args.enable_user:
            require("systemctl")
    # Keep a private run receipt. Pacman's detailed transaction log stays in /var/log/pacman.log.
    parent = private_dir(private_dir(state_root()) / "runs")
    record = Path(tempfile.mkdtemp(prefix="install-", dir=parent)) / "receipt.txt"
    lines = [f"Mode: {args.mode}", *(shlex.join(cmd) for cmd in commands),
             *(f"{e.action} {e.dest.relative_to(home)}" for e in entries)]
    def receipt(status):
        atomic_bytes(record, ("\n".join([*lines, f"Status: {status}"]) + "\n").encode())
    receipt("started")
    try:
        if commands:
            run(*commands[0])
        if entries:
            apply_desktop(entries, home)
        for command in commands[1:]:
            run(*command)
    except BaseException:
        receipt("interrupted or failed; earlier operations may have succeeded")
        raise
    receipt("completed")
    print(f"Telepítési jelentés: {record}")
    print("Befejezve. Ellenőrizd a konfigurációt; nincs automatikus kijelentkezés vagy újraindítás.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, UnicodeError) as exc:
        print(f"Hiba: {exc}", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as exc:
        print(f"A művelet sikertelen, leállás (kód: {exc.returncode}).", file=sys.stderr)
        sys.exit(1)
