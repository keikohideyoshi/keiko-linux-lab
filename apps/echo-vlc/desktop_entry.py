"""Register a per-user desktop launcher; preserve an existing launcher backup."""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


def escape(s):
    return str(s).replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def exec_arg(s):
    s = str(s)
    if any(ord(c) < 32 or ord(c) == 127 for c in s):
        raise ValueError("Unsupported control character in executable path")
    s = s.replace("%", "%%")
    for character in ('\\', '"', '`', '$'):
        s = s.replace(character, "\\" + character)
    return '"' + s + '"'


def launcher(base):
    return (
        "[Desktop Entry]\nType=Application\nName=Echo VLC\n"
        "Comment=YouTube zenelejátszó\n"
        "Exec=" + escape("/bin/bash " + exec_arg(base / "start.sh")) +
        "\nIcon=" + escape(base / "echo.svg") +
        "\nTerminal=false\nCategories=AudioVideo;Audio;Player;\nStartupNotify=false\n"
    )


def register():
    if os.geteuid() == 0:
        raise RuntimeError("Do not register desktop launchers as root")
    base = Path(__file__).resolve().parent
    target = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"
    if not target.is_absolute():
        raise ValueError("XDG_DATA_HOME must be absolute")
    for part in (target, *target.parents):
        if part.is_symlink() or (part.exists() and not part.is_dir()):
            raise RuntimeError(f"Unsafe launcher directory: {part}")
    target.mkdir(parents=True, exist_ok=True)
    file = target / "echo-vlc.desktop"
    data = launcher(base)
    if file.is_symlink() or (file.exists() and not file.is_file()):
        raise RuntimeError(f"Unsafe launcher path: {file}")
    if file.exists():
        existing = file.read_text(encoding="utf-8")
        if existing == data:
            print(f"Launcher unchanged: {file}")
            return
        if "Name=Echo VLC" not in existing.splitlines():
            raise RuntimeError("Refusing to overwrite an unrelated desktop launcher")
    fd, temp = tempfile.mkstemp(prefix=".echo-", suffix=".desktop", dir=target)
    temp = Path(temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
            os.fchmod(stream.fileno(), 0o644)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", str(temp)], check=True)
        if file.exists():
            fd, backup = tempfile.mkstemp(prefix="echo-vlc-backup-", suffix=".txt", dir=target)
            with os.fdopen(fd, "wb") as stream:
                stream.write(file.read_bytes())
            print(f"Old launcher backup: {backup}")
        os.replace(temp, file)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Registered launcher: {file}")


if __name__ == "__main__":
    register()
