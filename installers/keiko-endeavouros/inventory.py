#!/usr/bin/env python3
"""Private, versioned inventory of package names and enabled service units."""
import argparse
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from common import (ROOT, PACKAGE, UNIT, INVENTORY_FILES, atomic_bytes, fail,
                    in_repo, private_dir, read_names, require, run, safe_path,
                    select_inventory, state_root, user_only)

TIMER = "keiko-inventory.timer"
SERVICE = "keiko-inventory.service"
MARKER = "# Managed by Keiko Linux Lab inventory 1.2"
EXCLUDED = {TIMER, SERVICE}


def package_query(option):
    result = subprocess.run(["pacman", option], text=True, capture_output=True,
                            env={**os.environ, "LC_ALL": "C"})
    if result.returncode:
        # Empty filtered package lists can legitimately return 1.
        if not (option != "-Qq" and result.returncode == 1
                and not result.stdout.strip() and not result.stderr.strip()):
            fail(f"Pacman {option} sikertelen: {result.stderr.strip()}")
    items = sorted(set(result.stdout.splitlines()))
    if any(not PACKAGE.fullmatch(item) for item in items):
        fail(f"Érvénytelen csomaglista: {option}")
    return items


def enabled_units(scope):
    command = ["systemctl"]
    if scope == "user":
        command.append("--user")
    command.extend(["list-unit-files", "--state=enabled", "--no-legend", "--no-pager"])
    rows = run(*command, capture=True).stdout.splitlines()
    result = set()
    for row in rows:
        words = row.split()
        if len(words) >= 2 and words[1] == "enabled" and UNIT.fullmatch(words[0]):
            if words[0] not in EXCLUDED:
                result.add(words[0])
    return sorted(result)


def snapshot(base):
    require("pacman", "pacman-conf", "systemctl")
    if in_repo(base):
        fail("A leltár ne kerüljön a Git repóba.")
    base = private_dir(base)
    snapshots = private_dir(base / "snapshots")
    lock_path = safe_path(base / "lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fail("Már fut leltárfrissítés.")
        db = run("pacman-conf", "DBPath", capture=True).stdout.strip()
        if not db or not Path(db).is_absolute() or (Path(db) / "db.lck").exists():
            fail("Csomagkezelési művelet fut, vagy érvénytelen az adatbázis útvonala.")
        first = package_query("-Qq")
        native = package_query("-Qqen")
        foreign = package_query("-Qqem")
        data = {
            "all-installed.txt": first,
            "repo-explicit.txt": native,
            "aur-optional.txt": foreign,
            "services-system.txt": enabled_units("system"),
            "services-user.txt": enabled_units("user"),
        }
        if not first or not native or first != package_query("-Qq") or (Path(db) / "db.lck").exists():
            fail("Üres vagy időközben változó csomaglista; a korábbi leltár marad aktív.")
        pointer = safe_path(base / "CURRENT")
        if pointer.exists():
            previous = select_inventory(base)
            if all(read_names(previous / name, UNIT if name.startswith("services-") else PACKAGE) == entries
                   for name, entries in data.items()):
                print(f"Nincs változás. Aktív leltár: {previous}")
                return previous
        pending = Path(tempfile.mkdtemp(prefix=".pending-", dir=snapshots))
        try:
            for name, entries in data.items():
                atomic_bytes(pending / name, ("".join(item + "\n" for item in entries)).encode())
            now = datetime.now(timezone.utc)
            atomic_bytes(pending / "captured-at.txt", (now.isoformat() + "\n").encode())
            name = now.strftime("%Y%m%dT%H%M%SZ") + "-" + pending.name.rsplit("-", 1)[-1]
            # tempfile's random alphabet includes underscore; normalize for the pointer.
            name = name.replace("_", "x")
            dest = snapshots / name
            if dest.exists():
                fail("Már létezik ilyen pillanatkép.")
            pending.rename(dest)
            atomic_bytes(pointer, (name + "\n").encode())
            print(f"Új privát leltár: {dest}")
            return dest
        finally:
            if pending.exists():
                shutil.rmtree(pending)


def systemd_quote(text):
    if any(ord(c) < 32 or ord(c) == 127 for c in text):
        fail("Nem megfelelő útvonal a systemd egységhez.")
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'


def timer_files(base):
    directory = safe_path(Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "systemd/user")
    if in_repo(directory):
        fail("A systemd felhasználói egységek nem kerülhetnek a repóba.")
    command = " ".join(systemd_quote(s) for s in (sys.executable, "-B", str(ROOT / "inventory.py"),
                                                   "--output", str(base)))
    service = f"""{MARKER}
[Unit]
Description=Keiko Linux Lab package inventory

[Service]
Type=oneshot
UMask=0077
ExecStart={command}
"""
    timer = f"""{MARKER}
[Unit]
Description=Daily Keiko Linux Lab package inventory

[Timer]
OnCalendar=daily
Persistent=true
RandomizedDelaySec=15min

[Install]
WantedBy=timers.target
"""
    return directory, {SERVICE: service.encode(), TIMER: timer.encode()}


def enable_timer(base):
    directory, files = timer_files(base)
    # Never overwrite existing units from 1.1 or other unmanaged sources.
    for name, content in files.items():
        path = safe_path(directory / name)
        if path.exists() and (not path.is_file() or path.read_bytes() != content):
            fail(f"Már létező, eltérő egység: {path}. Először állítsd le és mentsd el kézzel.")
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = directory / name
        if not path.exists():
            atomic_bytes(path, content, 0o644)
    run("systemctl", "--user", "daemon-reload")
    run("systemctl", "--user", "enable", "--now", TIMER)
    print("Napi, felhasználói leltáridőzítő engedélyezve.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--enable-auto", action="store_true")
    modes.add_argument("--disable-auto", action="store_true")
    modes.add_argument("--status", action="store_true")
    parser.add_argument("--output", type=Path, help="Privát leltárkönyvtár a repón kívül.")
    args = parser.parse_args()
    user_only()
    base = safe_path(args.output.absolute() if args.output else state_root() / "inventory")
    if args.status:
        require("systemctl")
        run("systemctl", "--user", "list-timers", "--all", TIMER)
        return
    if args.disable_auto:
        require("systemctl")
        run("systemctl", "--user", "disable", "--now", TIMER)
        return
    if args.enable_auto:
        directory, files = timer_files(base)
        for name, content in files.items():
            path = safe_path(directory / name)
            if path.exists() and (not path.is_file() or path.read_bytes() != content):
                fail(f"Egy korábbi vagy eltérő egység létezik: {path}. Lásd a README-t.")
    # Default output uses a private parent directory; do not write into the repo.
    if not args.output:
        private_dir(state_root())
    snapshot(base)
    if args.enable_auto:
        enable_timer(base)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (RuntimeError, OSError, ValueError, UnicodeError, subprocess.CalledProcessError) as exc:
        print(f"Hiba: {exc}", file=sys.stderr)
        sys.exit(1)
