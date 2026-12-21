"""Maintenance operations for an Arch desktop, executed only after selection."""
import json
import os
import re
import shutil
import stat
import subprocess
from datetime import datetime
from pathlib import Path

HOME = Path.home()
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache")
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "endeavour-care"
PACMAN_CACHE = Path("/var/cache/pacman/pkg")
CORE_DIR = Path("/var/lib/systemd/coredump")


def run(args):
    p = subprocess.run(
        [str(x) for x in args], stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, errors="replace",
        env={**os.environ, "LC_ALL": "C"},
    )
    return p.returncode, p.stdout.strip()


def checked(args):
    rc, out = run(args)
    if rc:
        raise RuntimeError(out or f"Hibakód: {rc}")
    return out


def size(p):
    rc, out = run(["du", "-sxB1", "--", p])
    if rc or not out:
        return None
    try:
        return int(out.split()[0])
    except (ValueError, IndexError):
        return None


def safe(p):
    """Only real user-owned cache paths below a non-symlink home cache."""
    p = Path(p)
    try:
        return (
            p.is_absolute() and p.is_dir() and not p.is_symlink()
            and p.resolve() == p and p.is_relative_to(CACHE)
            and CACHE.resolve() == CACHE.absolute() and CACHE.is_relative_to(HOME)
            and CACHE != HOME and p.stat().st_uid == os.getuid()
        )
    except OSError:
        return False


def item(key, name, amount, detail="", path=None):
    return dict(key=key, name=name, bytes=amount, detail=detail, path=str(path) if path else None)


def candidates(d, uninstalled=False):
    """Parse a single paccache dry run; do not turn an unknown amount into zero."""
    try:
        if not stat.S_ISDIR(Path(d).stat().st_mode):
            return None
    except FileNotFoundError:
        return 0
    except OSError:
        return None
    flag = "-duk0" if uninstalled else "-dk3"
    out = checked(["paccache", flag, "--nocolor", "-c", d])
    match = re.search(r"disk space saved:\s*([\d.]+)\s*([KMGTPE]?i?B)", out)
    if match:
        units = {"B": 1}
        for index, prefix in enumerate("KMGTPE", 1):
            units[prefix + "iB"] = 1024 ** index
            units[prefix + "B"] = 1000 ** index
        if match[2] in units:
            return int(float(match[1]) * units[match[2]])
    return 0 if "no candidate" in out.lower() else None


def yay_dirs():
    p = CACHE / "yay"
    return sorted(x for x in p.iterdir() if safe(x)) if safe(p) else []


def yay_candidates(uninstalled=False):
    results = [candidates(d, uninstalled) for d in yay_dirs()]
    if any(n is None for n in results):
        return None
    return sum(results)


def aged(p, pattern):
    p = Path(p)
    if not p.exists():
        return 0
    rc, out = run(["find", p, "-xdev", "-maxdepth", "1", "-type", "f",
                   "-name", pattern, "-mtime", "+14", "-printf", "%b\n"])
    return sum(int(x) * 512 for x in out.splitlines() if x.isdigit()) if not rc else None


def journals():
    total = 0
    for root in [Path("/var/log/journal"), Path("/run/log/journal")]:
        if not root.exists():
            continue
        rc, out = run(["find", root, "-xdev", "-type", "f", "-name", "*@*.journal*",
                       "-mtime", "+14", "-printf", "%b\n"])
        if rc:
            return None
        total += sum(int(x) * 512 for x in out.splitlines() if x.isdigit())
    return total


def browsers():
    result = []
    for base in [CACHE / "mozilla/firefox", CACHE / "chromium", CACHE / "google-chrome",
                 CACHE / "google-chrome-beta", CACHE / "BraveSoftware/Brave-Browser",
                 CACHE / "microsoft-edge", CACHE / "vivaldi"]:
        if not safe(base):
            continue
        for profile in base.iterdir():
            if not safe(profile):
                continue
            for name in ["cache2", "Cache", "Code Cache", "GPUCache"]:
                p = profile / name
                if safe(p):
                    result.append(item("browser", str(p.relative_to(CACHE)), size(p),
                                       "Csak gyorsítótár; böngésző bezárása szükséges.", p))
    return result


def scan():
    rows = []
    modules = [
        ("pacman", "Pacman – régebbi verziók", lambda: candidates(PACMAN_CACHE),
         "Normál tároló: 3 verzió megtartása."),
        ("pacman-uninstalled", "Pacman – eltávolított csomagok", lambda: candidates(PACMAN_CACHE, True),
         "Opcionális: minden archivált verzió törlése; átfedhet a fenti sorral."),
        ("yay", "AUR / yay – régebbi verziók", yay_candidates,
         "Csak csomagarchívumok; 3 verzió megtartása."),
        ("yay-uninstalled", "AUR / yay – eltávolított csomagok", lambda: yay_candidates(True),
         "Opcionális: minden archivált verzió; átfedhet a fenti sorral."),
        ("journal", "Rendszernaplók", journals,
         "Közelítő becslés fájlkor alapján; csak archivált naplók."),
        ("core", "Memóriakiírások", lambda: aged(CORE_DIR, "core.*"),
         "14 napnál régebbi fájlok."),
        ("temp", "Ideiglenes fájlok", lambda: None,
         "A systemd-tmpfiles szabályai szerint; méret nem becsült."),
    ]
    for key, name, fn, detail in modules:
        try:
            rows.append(item(key, name, fn(), detail))
        except Exception as exc:
            rows.append(item(key, name, None, str(exc)))
    p = CACHE / "thumbnails"
    if safe(p):
        rows.append(item("cache", "Bélyegképek", size(p), "Újragenerálható előnézetek.", p))
    return rows


def apps():
    if not safe(CACHE):
        return []
    excluded = {"yay", "paru", "mozilla", "chromium", "google-chrome", "google-chrome-beta",
                "BraveSoftware", "microsoft-edge", "vivaldi", "thumbnails"}
    return [
        item("cache", p.name, size(p), "Egyedi gyorsítótár; offline adatok is lehetnek benne.", p)
        for p in sorted(CACHE.iterdir()) if safe(p) and p.name not in excluded
    ]


def check_package_lock():
    """Never start cache cleanup while a known Pacman transaction is running."""
    db = Path(checked(["pacman-conf", "DBPath"]))
    if not db.is_absolute() or not db.is_dir():
        raise RuntimeError("Érvénytelen Pacman-adatbázis.")
    if (db / "db.lck").exists():
        raise RuntimeError("Csomagkezelési művelet fut. Próbáld később.")


def refuse_mounts(p):
    # JSON preserves mount paths, including spaces and non-ASCII characters.
    data = json.loads(checked(["findmnt", "--json", "--list", "--output", "TARGET"]))
    mounts = data.get("filesystems")
    if not isinstance(mounts, list) or not mounts:
        raise RuntimeError("Nem ellenőrizhetők a csatolt fájlrendszerek.")
    for row in mounts:
        value = row.get("target")
        if not isinstance(value, str) or not Path(value).is_absolute():
            raise RuntimeError("Érvénytelen csatolási lista.")
        q = Path(value)
        if q == p or q.is_relative_to(p):
            raise RuntimeError("Csatolt fájlrendszer: " + str(q))


def remove_cache(p):
    """Open each ancestor without following symlinks before the final removal."""
    if not safe(p) or p == CACHE or not shutil.rmtree.avoids_symlink_attacks:
        raise RuntimeError("Nem biztonságos törlési útvonal.")
    expected = p.lstat()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in p.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        actual = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        if (actual.st_dev, actual.st_ino) != (expected.st_dev, expected.st_ino):
            raise RuntimeError("A gyorsítótár időközben megváltozott.")
        refuse_mounts(p)
        shutil.rmtree(p.name, dir_fd=fd)
    finally:
        os.close(fd)


def clean(row):
    if os.geteuid() == 0:
        raise RuntimeError("Ne futtasd rootként!")
    k = row["key"]
    commands = []
    if k in {"pacman", "pacman-uninstalled", "yay", "yay-uninstalled"}:
        check_package_lock()
        flag = "-ruk0" if k.endswith("-uninstalled") else "-rk3"
        if k.startswith("pacman"):
            # Scope exactly matches the preview, not other cache directories.
            if PACMAN_CACHE.is_dir():
                if PACMAN_CACHE.resolve() != PACMAN_CACHE:
                    raise RuntimeError("A Pacman gyorsítótár szimbolikus útvonal; kézi ellenőrzés szükséges.")
                refuse_mounts(PACMAN_CACHE)
                commands = [["pkexec", "/usr/bin/paccache", flag, "--nocolor", "-c", PACMAN_CACHE]]
        else:
            for d in yay_dirs():
                refuse_mounts(d)
                commands.append(["paccache", flag, "--nocolor", "-c", d])
    elif k == "journal":
        commands = [["pkexec", "/usr/bin/journalctl", "--vacuum-time=14d"]]
    elif k == "core":
        if CORE_DIR.exists():
            if CORE_DIR.resolve() != CORE_DIR:
                raise RuntimeError("A memóriakiírások útvonala szimbolikus link.")
            refuse_mounts(CORE_DIR)
            commands = [["pkexec", "/usr/bin/find", CORE_DIR, "-xdev", "-maxdepth", "1",
                         "-type", "f", "-name", "core.*", "-mtime", "+14", "-delete"]]
    elif k == "temp":
        commands = [["pkexec", "/usr/bin/systemd-tmpfiles", "--clean"]]
    elif k in {"cache", "browser"}:
        p = Path(row["path"])
        allowed = {r["path"] for r in (
            browsers() if k == "browser" else apps() + [item("cache", "", 0, path=CACHE / "thumbnails")]
        )}
        if not safe(p) or str(p) not in allowed:
            raise RuntimeError("Nem engedélyezett útvonal.")
        if k == "browser":
            rc, out = run(["ps", "-u", str(os.getuid()), "-o", "comm="])
            if rc or re.search(r"firefox|chrom|brave|edge|vivaldi", out, re.I):
                raise RuntimeError("Zárd be a böngészőket a takarítás előtt.")
        remove_cache(p)
        return "Törölve"
    else:
        raise RuntimeError("Ismeretlen modul.")
    for command in commands:
        checked(command)
    return "Befejezve" if commands else "Nincs törlendő cél."


def diagnose():
    tasks = [
        ("Csomagadatbázis", ["pacman", "-Dk"]),
        ("Rendszerfájlok (részletes)", ["pacman", "-Qkk"]),
        ("Árva csomagok", ["pacman", "-Qtdq"]),
        ("Sikertelen rendszerszolgáltatások", ["systemctl", "--failed", "--no-pager"]),
        ("Sikertelen felhasználói szolgáltatások", ["systemctl", "--user", "--failed", "--no-pager"]),
        ("TRIM időzítő", ["systemctl", "status", "fstrim.timer", "--no-pager"]),
        ("TRIM támogatás", ["lsblk", "-D"]),
        ("Konfigurációs maradványok", ["pacdiff", "-o"]),
    ]
    result = []
    for name, cmd in tasks:
        try:
            rc, out = run(cmd)
            result.append(f'{name} (kód: {rc})\n{out or "Nincs kimenet"}')
        except OSError as exc:
            result.append(f"{name}: {exc}")
    return "\n\n".join(result)


def free():
    return shutil.disk_usage("/").free


def history_path(create=False):
    if not STATE.is_absolute():
        raise RuntimeError("Az XDG_STATE_HOME csak abszolút útvonal lehet.")
    for p in (STATE, *STATE.parents):
        if p.is_symlink() or (p.exists() and not p.is_dir()):
            raise RuntimeError("Nem biztonságos előzménykönyvtár.")
    if create:
        STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
        if STATE.stat().st_uid != os.getuid():
            raise RuntimeError("Az előzménykönyvtár nem a felhasználóé.")
    path = STATE / "history.jsonl"
    if path.is_symlink():
        raise RuntimeError("Szimbolikus link az előzményfájl.")
    if path.exists():
        st = path.stat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:
            raise RuntimeError("Nem biztonságos előzményfájl.")
    return path


def history():
    p = history_path()
    return p.read_text(encoding="utf-8") if p.exists() else ""


def execute(rows):
    if os.geteuid() == 0:
        raise RuntimeError("Ne futtasd rootként!")
    # Check that history can be recorded before doing any cleanup.
    path = history_path(create=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        st = os.fstat(stream.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1:
            raise RuntimeError("Nem biztonságos előzményfájl.")
        os.fchmod(stream.fileno(), 0o600)
        before = free()
        results = []
        for row in rows:
            try:
                results.append({"name": row["name"], "ok": True, "message": clean(row)})
            except Exception as exc:
                results.append({"name": row["name"], "ok": False, "message": str(exc)})
        record = {"date": datetime.now().astimezone().isoformat(timespec="seconds"),
                  "root_delta_bytes": free() - before, "operations": results}
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
    return record
