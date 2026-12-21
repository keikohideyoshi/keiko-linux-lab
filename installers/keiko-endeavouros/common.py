"""Shared validation and file helpers for Keiko EndeavourOS Installer."""
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
PACKAGE = re.compile(r"[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*\Z")
UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@:-]*\.(?:service|socket|timer|target|path|mount|automount)\Z")
INVENTORY_FILES = (
    "all-installed.txt", "repo-explicit.txt", "aur-optional.txt",
    "services-system.txt", "services-user.txt",
)
SNAPSHOT = re.compile(r"[0-9]{8}T[0-9]{6}Z-[A-Za-z0-9]+\Z")


def fail(message):
    raise RuntimeError(message)


def user_only():
    if os.geteuid() == 0:
        fail("Normál felhasználóként futtasd, ne sudo-val!")


def require(*commands):
    for command in commands:
        if not shutil.which(command):
            fail(f"Hiányzó parancs: {command}")


def run(*args, capture=False, check=True):
    return subprocess.run(args, text=True, check=check, stdout=subprocess.PIPE if capture else None,
                          env={**os.environ, "LC_ALL": "C"})


def safe_path(path):
    """Reject symlinks/non-directory parents, even when a leaf does not exist."""
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        fail(f"Nem biztonságos útvonal: {path}")
    for parent in reversed(path.parents):
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            fail(f"Nem biztonságos szülőkönyvtár: {parent}")
    if path.is_symlink():
        fail(f"Szimbolikus link: {path}")
    return path


def private_dir(path):
    path = safe_path(path)
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if not path.is_dir() or path.stat().st_uid != os.getuid():
        fail(f"Nem saját könyvtár: {path}")
    # Do not silently change permissions of existing shared directories.
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        fail(f"Nem privát könyvtár: {path}. Ellenőrizd a jogosultságát (700).")
    return path


def atomic_bytes(path, data, mode=0o600):
    """Publish a complete file in its own directory, never follow a symlink."""
    path = safe_path(path)
    if path.exists() and not path.is_file():
        fail(f"Nem szabályos fájl: {path}")
    fd, name = tempfile.mkstemp(prefix=".keiko-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_names(path, regex):
    path = safe_path(path)
    if not path.is_file():
        fail(f"Hiányzó lista: {path}")
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        value = line.partition("#")[0].strip()
        if not value:
            continue
        if not regex.fullmatch(value):
            fail(f"Érvénytelen listaelem ({path.name}): {value}")
        if value not in names:
            names.append(value)
    return names


def state_root():
    # Keep exported inventories and overwritten configurations outside Git.
    path = safe_path(Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / "keiko-installer")
    if in_repo(path):
        fail("A helyi állapot és mentések nem kerülhetnek a Git repóba.")
    return path


def select_inventory(path):
    path = safe_path(path.absolute())
    pointer = safe_path(path / "CURRENT")
    if pointer.exists():
        if not pointer.is_file():
            fail("A CURRENT nem szabályos fájl.")
        name = pointer.read_text(encoding="utf-8").strip()
        if not SNAPSHOT.fullmatch(name):
            fail("Érvénytelen CURRENT leltármutató.")
        path = safe_path(path / "snapshots" / name)
    if not path.is_dir():
        fail(f"Hiányzó leltárkönyvtár: {path}")
    return path


def in_repo(path):
    return path.resolve().is_relative_to(REPO.resolve())
