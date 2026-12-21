# Source from start.sh or install.sh, not a standalone command.
die() { printf 'Hiba: %s\n' "$*" >&2; exit 1; }
normal_user() { (( EUID != 0 )) || die "Normál felhasználóként futtasd, ne sudo-val."; }
arch_host() {
    [[ -r /etc/os-release ]] || return 1
    (
        source /etc/os-release
        [[ ${ID:-} == arch || ${ID:-} == endeavouros || " ${ID_LIKE:-} " == *" arch "* ]]
    )
}
native_check() {
    local cmd missing=0
    for cmd in ffmpeg deno; do
        if ! command -v "$cmd" >/dev/null; then
            printf 'Hiányzó rendszerfüggőség: %s\n' "$cmd" >&2
            missing=1
        fi
    done
    (( ! missing ))
}
venv_python() {
    [[ ! -L .venv && -d .venv && -f .venv/pyvenv.cfg && -x .venv/bin/python ]] || return 1
    .venv/bin/python -B -c 'import pathlib, sys; assert sys.prefix != sys.base_prefix and pathlib.Path(sys.prefix).resolve() == pathlib.Path(".venv").resolve()'
}
python_check() {
    venv_python || return 1
    .venv/bin/python -B - <<'PY' || return 1
import PyQt6.QtWidgets
import vlc
import yt_dlp
from importlib.metadata import version
native_version = vlc.libvlc_get_version()
if not native_version:
    raise RuntimeError("libVLC could not be loaded.")
print("libVLC:", native_version.decode("utf-8", "replace"))
print("PyQt6:", version("PyQt6"))
print("yt-dlp:", version("yt-dlp"))
PY
    .venv/bin/python -m pip check
}
