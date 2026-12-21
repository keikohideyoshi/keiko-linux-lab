"""Interactive, resumable Arch/EndeavourOS post-installation coordinator."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
INSTALLER = REPO / "installers/keiko-endeavouros"
SCRIPTS = REPO / "scripts/installation"
PYTHON = REPO / "Python Essentials"
SCHEMA = 1
PACKAGE = re.compile(r"[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*\Z")
DESKTOPS = ("i3", "bspwm", "hyprland", "xfce4")
NVIDIA = ("nvidia-open", "nvidia-open-lts", "nvidia-open-dkms")
AUR = ("yay", "cisco-secure-client", "vmware-horizon-client", "madbfs-bin")


class Stop(RuntimeError):
    """An incomplete run can be continued after a safe, explicit stop."""


def info(message=""):
    print(message, flush=True)


def yes(question, default=False):
    while True:
        reply = input(f"{question} [{'I/n' if default else 'i/N'}] ").strip().lower()
        if not reply:
            return default
        if reply in {"i", "igen", "y", "yes"}:
            return True
        if reply in {"n", "nem", "no"}:
            return False
        info("Válaszolj i (igen) vagy n (nem) betűvel.")


def choose(question, options, default):
    info(question)
    for i, (value, label) in enumerate(options, 1):
        info(f"  {i}. {label}" + (" (alapértelmezett)" if value == default else ""))
    while True:
        answer = input("Választás: ").strip()
        if not answer:
            return default
        if len(answer) <= 3 and answer.isascii() and answer.isdecimal() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1][0]
        info("A fenti lehetőségek egyikének számát add meg.")


def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE).strip()


def installed(package):
    return subprocess.run(["pacman", "-Q", package], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def hardware(sysfs=Path("/sys/bus/pci/devices"), cpuinfo=Path("/proc/cpuinfo")):
    # Detect PCI display vendors, not driver compatibility, and allow multiple GPUs.
    vendors = set()
    for device in sysfs.glob("*"):
        try:
            if (device / "class").read_text().strip().startswith("0x03"):
                vendors.add((device / "vendor").read_text().strip().lower())
        except OSError:
            continue
    try:
        cpu = cpuinfo.read_text()
    except OSError:
        cpu = ""
    microcode = "amd-ucode" if "AuthenticAMD" in cpu else "intel-ucode" if "GenuineIntel" in cpu else ""
    return vendors, microcode


def read_packages(path):
    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        for name in line.partition("#")[0].split():
            if not PACKAGE.fullmatch(name):
                raise Stop(f"Érvénytelen csomagnév: {path}: {name}")
            result.append(name)
    return result


def safe_path(path):
    # No symlink traversal in local writes, backups, or copied source paths.
    if not path.is_absolute() or ".." in path.parts:
        raise Stop(f"Nem biztonságos útvonal: {path}")
    for parent in (path, *path.parents):
        if parent.is_symlink():
            raise Stop(f"Szimbolikus link: {parent}")
    return path


def private_dir(path):
    safe_path(path)
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    s = path.stat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
        raise Stop(f"Nem privát könyvtár: {path} (saját tulajdon, 700 szükséges)")
    return path


def atomic(path, content, mode=0o600):
    safe_path(path)
    if path.exists() and not path.is_file():
        raise Stop(f"Nem szabályos fájl: {path}")
    fd, tmp = tempfile.mkstemp(prefix=".quick-start-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@dataclass(frozen=True)
class Plan:
    desktop: str
    daily: bool
    audio: bool
    manager: str
    microcode: str
    intel: bool
    amd: bool
    nvidia: str
    phone: bool
    echo: bool
    care: bool
    tf: bool
    browser: bool
    aur: list[str]
    trim: bool
    inventory: bool

    def validate(self):
        if self.desktop not in DESKTOPS or self.manager not in ("", "lightdm", "sddm"):
            raise Stop("Érvénytelen asztali profil vagy bejelentkezés.")
        if self.manager and self.manager != ("sddm" if self.desktop == "hyprland" else "lightdm"):
            raise Stop("A bejelentkezés-kezelő nem illik a profilhoz.")
        if self.microcode not in ("", "amd-ucode", "intel-ucode") or self.nvidia not in ("", *NVIDIA):
            raise Stop("Érvénytelen hardverválasztás.")
        if not isinstance(self.aur, list) or any(x not in AUR for x in self.aur) or len(set(self.aur)) != len(self.aur):
            raise Stop("Érvénytelen AUR választás.")
        for key, value in asdict(self).items():
            if key not in {"desktop", "manager", "microcode", "nvidia", "aur"} and type(value) is not bool:
                raise Stop(f"Érvénytelen kapcsoló: {key}")
        if self.browser and not self.tf:
            raise Stop("A Playwright böngésző csak a Python Essentials mellé választható.")


def design():
    vendors, microcode = hardware()
    info("\n=== Hardver és rendszer ===")
    info(f"{platform.machine()} | kernel: {platform.release()}")
    info(f"Észlelt GPU-vendorok: {', '.join(sorted(vendors)) or 'nem azonosítható'}")
    # PCI IDs are available even on a minimal system without pciutils/lspci.
    for device in Path("/sys/bus/pci/devices").glob("*"):
        try:
            if (device / "class").read_text().strip().startswith("0x03"):
                vendor = (device / "vendor").read_text().strip()
                model = (device / "device").read_text().strip()
                info(f"  PCI {device.name}: {vendor}:{model}")
        except OSError:
            continue
    try:
        cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name") and ":" in line), "")
        if cpu:
            info("CPU: " + cpu)
    except OSError:
        pass
    if shutil.which("lspci"):
        for line in output("lspci", "-nn").splitlines():
            if re.search(r"VGA|3D controller|Display controller", line, re.I):
                info(line)
    info("A GPU-azonosító csak támpont; a pontos típus és driver támogatását neked kell ellenőrizned.")
    desktop = choose("\nMelyik Keiko asztali környezetet szeretnéd?", [
        ("i3", "i3 / X11 (a fő, EndeavourOS-alapú Keiko profil)"),
        ("bspwm", "bspwm / X11 + Polybar"),
        ("hyprland", "Hyprland / Wayland"),
        ("xfce4", "XFCE / X11 + Keiko Conky és Fastfetch"),
    ], "i3")
    manager_name = "sddm" if desktop == "hyprland" else "lightdm"
    manager = manager_name if yes(f"Telepítsük és engedélyezzük a(z) {manager_name} grafikus belépést?", True) else ""
    audio = False
    if installed("pulseaudio"):
        info("PulseAudio telepítve: nem cseréljük le automatikusan.")
    else:
        audio = yes("PipeWire + WirePlumber hangrendszer?", True)
    microcode = microcode if microcode and yes(f"{microcode} CPU mikroprogram telepítése?", True) else ""
    intel = "0x8086" in vendors and yes("Intel GPU: Mesa/Vulkan Intel csomagok? (kompatibilitás ellenőrzése után)")
    amd = "0x1002" in vendors and yes("AMD GPU: ellenőrizted az amdgpu/RADV kompatibilitást, használjuk a Radeon segédet?")
    nvidia = ""
    if "0x10de" in vendors:
        info("NVIDIA észlelve. Régi GPU-khoz vagy egyedi kernelhez kézi felülvizsgálat szükséges.")
        nvidia = choose("Csak ellenőrzött GPU- és kernelkompatibilitás esetén válassz:", [
            ("", "Kihagyás, kézi driver beállítás"),
            ("nvidia-open", "nvidia-open (csak linux kernel)"),
            ("nvidia-open-lts", "nvidia-open-lts (csak linux-lts kernel)"),
            ("nvidia-open-dkms", "nvidia-open-dkms (a megfelelő kernel header csomagokkal)")
        ], "")
    info("\n=== Alkalmazások ===")
    daily = yes("Mindennapi alkalmazások (Firefox, Chromium, LibreOffice HU, VLC stb.)?", True)
    phone = yes("Telefonos eszközök (scrcpy, android-tools/ADB)?", True)
    echo = yes("Echo VLC telepítése és Rofi-menüindító?", True)
    care = yes("Endeavour Care függőségeinek telepítése?", True)
    tf = yes("Python Essentials a TF-programokhoz?", True)
    browser = tf and yes("Playwright Chromium a TF fordulóletöltőhöz? (jelentős letöltés)", True)
    info("\n=== Opcionális AUR csomagok ===")
    info("Nem hivatalos csomagforrás. Mindegyiknél külön forráskód-ellenőrzés szükséges.")
    aur = [pkg for pkg in AUR if not installed(pkg) and yes(f"Felajánljuk a(z) {pkg} ellenőrzött AUR telepítését?")]
    trim = yes("Engedélyezzük a heti fstrim.timer egységet? (csak TRIM-et támogató SSD esetén)")
    inventory = yes("Napi privát automatikus rendszerleltár?", True)
    plan = Plan(desktop, daily, audio, manager, microcode, intel, amd, nvidia, phone, echo, care, tf, browser, aur, trim, inventory)
    plan.validate()
    return plan


def native_packages(p):
    # Reuse canonical package lists, selecting only the chosen desktop.
    base = read_packages(SCRIPTS / "packages/base.txt")
    apps = read_packages(SCRIPTS / "packages/applications.txt")
    if p.desktop == "i3":
        # The existing default is a combined i3/application manifest.
        desktop = [x for x in read_packages(INSTALLER / "packages/repo-explicit.txt") if x not in apps]
        desktop += ["xorg-server", "xorg-xinit", "xorg-xsetroot", "xorg-setxkbmap",
                    "lm_sensors", "papirus-icon-theme", "ttf-font-awesome", "xdg-user-dirs",
                    "firefox"]  # browser keybinding fallback
    elif p.desktop in {"bspwm", "hyprland"}:
        desktop = read_packages(REPO / "dotfiles" / p.desktop / "packages-arch.txt")
        if p.desktop == "bspwm":
            desktop += ["xorg-server", "xorg-xinit", "polkit-gnome", "feh", "dex", "xdg-user-dirs"]
    else:
        # XFCE is a stock session with only the repository's monitor/theme add-ons.
        desktop = ["xfce4-session", "xfce4-panel", "xfce4-settings", "xfdesktop", "xfwm4",
                   "xfce4-appfinder", "xfce4-terminal", "xfce4-power-manager", "xfce4-notifyd",
                   "thunar", "tumbler", "xorg-server", "xorg-xinit", "conky", "fastfetch",
                   "noto-fonts", "ttf-nerd-fonts-symbols", "iproute2", "playerctl",
                   "polkit-gnome", "xdg-user-dirs"]
    packages = base + ["python", "base-devel", "pciutils", "mesa", "linux-firmware", "polkit", "xdg-utils"] + desktop
    if p.daily:
        packages += apps + ["vlc-plugins-all"]
    if p.manager == "lightdm":
        packages += ["lightdm", "lightdm-gtk-greeter"]
    elif p.manager == "sddm":
        packages += ["sddm"]
    if p.audio:
        packages += ["pipewire", "pipewire-audio", "pipewire-alsa", "pipewire-pulse", "wireplumber", "pavucontrol"]
    if p.microcode:
        packages.append(p.microcode)
    if p.intel:
        packages += ["vulkan-intel", "vulkan-icd-loader", "vulkan-tools"]
    if p.phone:
        packages += ["scrcpy", "android-tools"]
    if p.echo:
        packages += ["vlc", "vlc-plugins-all", "ffmpeg", "deno", "python-pip", "xcb-util-cursor"]
    if p.care:
        packages += ["pyside6", "pacman-contrib", "polkit", "util-linux", "procps-ng",
                     "coreutils", "findutils", "systemd"]
    return list(dict.fromkeys(packages))


def script(folder, name, *args):
    return ["bash", str(folder / name), *args]


def planned_steps(p):
    # All optional native upgrades and AUR builds precede Python venv creation.
    steps = ["native"]
    if p.amd:
        steps.append("amd")
    if p.nvidia:
        steps.append("nvidia")
    steps.extend("aur:" + pkg for pkg in p.aur)
    steps.append("desktop")
    if p.manager:
        steps.append("display")
    if p.trim:
        steps.append("trim")
    if p.tf:
        steps.append("tf")
    if p.echo:
        steps.append("echo")
    if p.care:
        steps.append("care")
    if p.inventory:
        steps.append("inventory")
    steps.append("check")
    return steps


def show_plan(p):
    info("\n=== Telepítési terv ===")
    info("Asztali profil: " + p.desktop)
    info("Grafikus bejelentkezés: " + (p.manager or "kézi indítás / meglévő kezelő"))
    info("Lépések: " + " → ".join(planned_steps(p)))
    info("Hivatalos csomagok (teljes rendszerfrissítéssel, nem részleges frissítés):")
    info("  " + " ".join(native_packages(p)))
    if p.amd:
        info("AMD: a repó Radeon telepítője külön előnézettel.")
    if p.nvidia:
        info("NVIDIA: " + p.nvidia + " a repó NVIDIA telepítőjével, külön ellenőrzéssel.")
    if p.tf:
        info("Python Essentials: saját hivatalos natív csomaglistája + izolált TF venv" +
             (" + Playwright Chromium" if p.browser else ", Chromium nélkül"))
    if p.aur:
        info("AUR: " + ", ".join(p.aur) + " (egyenkénti kézi jóváhagyás)")
    info("A konfigurációk másolása mentéssel történik; meglévő eltérő fájlokról külön dönthetsz.")
    info("Nem módosítunk partíciót, bootloadert, hálózatot, autologint vagy személyes adatokat.")
    info("A műveletek nem atomi rendszer-visszaállítások; megszakítás után folytathatók.")


def desktop_entries(profile, home):
    # Explicit reviewed allowlists; do not copy unknown/locally added credentials.
    source = REPO / "dotfiles" / profile
    manifest = HERE / f"{profile}-files.tsv"
    entries = []
    seen = set()
    if os.environ.get("XDG_CONFIG_HOME") not in (None, "", str(home / ".config")):
        raise Stop("A Keiko profilok az alapértelmezett ~/.config útvonalat igénylik.")
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        rel, dst = map(Path, line.split("\t"))
        for path in (rel, dst):
            if path.is_absolute() or ".." in path.parts or path in (Path("."),):
                raise Stop("Hibás konfigurációs manifest.")
        src, dest = safe_path(source / rel), safe_path(home / ".config" / dst)
        if dest in seen or not src.is_file() or (dest.exists() and not dest.is_file()):
            raise Stop(f"Hiányzó forrás, duplikáció vagy hibás cél: {src} → {dest}")
        seen.add(dest)
        mode = 0o755 if src.stat().st_mode & 0o111 else 0o644
        status = "ÚJ"
        if dest.exists():
            status = "AZONOS" if src.read_bytes() == dest.read_bytes() and stat.S_IMODE(dest.stat().st_mode) == mode else "ELTÉR"
        entries.append((src, dest, mode, status))
    return entries


def apply_entries(entries, home, run_dir, replace):
    # Back up all conflicting destination files before replacing the first.
    conflicts = [item for item in entries if item[3] == "ELTÉR"]
    if conflicts and replace:
        backup = private_dir(run_dir / ("desktop-backup-" + uuid.uuid4().hex[:12]))
        for _, dest, _, _ in conflicts:
            target = backup / dest.relative_to(home)
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            shutil.copy2(safe_path(dest), target)
        info(f"Konfigurációs mentés: {backup}")
    for src, dest, mode, status in entries:
        if status == "AZONOS" or (status == "ELTÉR" and not replace):
            continue
        if status == "ÚJ" and dest.exists():
            raise Stop(f"A célfájl időközben létrejött: {dest}")
        safe_path(dest.parent).mkdir(parents=True, exist_ok=True)
        atomic(dest, src.read_bytes(), mode)


def display_guard(manager):
    # Do not force-replace a display-manager alias or an enabled rival.
    alias = Path("/etc/systemd/system/display-manager.service")
    if alias.is_symlink() and alias.resolve().name != f"{manager}.service":
        raise Stop("Másik display manager van beállítva. Kézzel vizsgáld felül, nem írjuk felül.")
    for rival in ("lightdm", "sddm", "gdm", "lxdm", "ly", "greetd", "xdm"):
        if rival != manager:
            proc = subprocess.run(["systemctl", "is-enabled", f"{rival}.service"],
                                  capture_output=True, text=True)
            active = subprocess.run(["systemctl", "is-active", f"{rival}.service"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if proc.stdout.strip() in {"enabled", "enabled-runtime", "linked", "linked-runtime", "alias"} or active.returncode == 0:
                raise Stop("Másik engedélyezett vagy aktív display manager: " + rival)


class Run:
    def __init__(self, path, plan, commit, completed=None, skipped=None):
        self.path, self.plan, self.commit = path, plan, commit
        self.completed = list(completed or [])
        self.skipped = list(skipped or [])
        ordered = planned_steps(plan)
        if self.completed != ordered[:len(self.completed)] or any(s not in self.completed for s in self.skipped):
            raise Stop("Sérült folytatási állapot.")

    def save(self):
        atomic(self.path / "state.json", (json.dumps({
            "schema": SCHEMA, "repository": str(REPO), "commit": self.commit,
            "plan": asdict(self.plan), "completed": self.completed, "skipped": self.skipped
        }, ensure_ascii=False, indent=2) + "\n").encode())

    def log(self, message):
        line = f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
        # The private directory is under the user's state directory; do not follow links.
        path = safe_path(self.path / "run.log")
        fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            stream.write(line + "\n")
        info(line)

    def call(self, cmd, cwd=None, allow_failure=False):
        cmd = [str(x) for x in cmd]
        self.log("$ " + shlex.join(cmd))
        code = subprocess.run(cmd, cwd=cwd).returncode
        self.log(f"Kilépési kód: {code}")
        if code and not allow_failure:
            raise Stop(f"Sikertelen parancs ({code}). A hibát javítsd, majd folytasd a Quick Startot.")
        return code

    def aur(self, pkg):
        if installed(pkg):
            info(f"{pkg} már telepítve van.")
            return True
        helper = SCRIPTS / "aur-package-installer.sh"
        area = private_dir(self.path / ("aur-" + pkg + "-" + uuid.uuid4().hex[:8]))
        self.call(["bash", helper, "--fetch", pkg, "--directory", area])
        if not yes(f"Letölthetjük a(z) {pkg} AUR forrását ellenőrzéshez?"):
            return False
        self.call(["bash", helper, "--fetch", pkg, "--directory", area, "--apply"])
        entries = [p for p in area.iterdir() if p.is_dir() and not p.is_symlink()]
        if len(entries) != 1:
            raise Stop("Nem azonosítható az AUR checkout.")
        checkout = entries[0]
        info(f"Másik terminálban ellenőrizd a PKGBUILD-et és az összes többi fájlt:\n  cd {shlex.quote(str(checkout))}")
        info("Ne futtass ismeretlen vagy ellenőrizetlen kódot. Nézd át a forrásokat és a függőségeket is.")
        if input("Ha mindent ellenőriztél és jóváhagyod, írd be: ELLENORIZTEM (egyébként kihagyás): ").strip() != "ELLENORIZTEM":
            return False
        self.call(["bash", helper, "--build", checkout, "--reviewed", "--install"])
        self.call(["bash", helper, "--build", checkout, "--reviewed", "--install", "--apply"])
        if not installed(pkg):
            raise Stop(f"Az AUR-csomag nem települt: {pkg}")
        return True

    def desktop(self):
        p = self.plan
        if p.desktop == "i3":
            self.call(script(INSTALLER, "install.sh", "desktop", "--replace", "--dry-run"))
            replace = yes("Engedélyezed az eltérő konfigurációk cseréjét automatikus mentéssel?")
            self.call(script(INSTALLER, "install.sh", "desktop", "--replace" if replace else "--keep-existing", "--apply"))
            if not replace:
                info("A meglévő eltérő fájlok megmaradtak; vegyes profil lehetséges.")
            self.call(["i3", "-C", "-c", Path.home() / ".config/i3/config"])
        else:
            home = Path.home()
            entries = desktop_entries(p.desktop, home)
            for _, dest, _, status in entries:
                info(f"  {status:7} {dest.relative_to(home)}")
            replace = yes("Engedélyezed az eltérő konfigurációk cseréjét automatikus mentéssel?") if any(e[3] == "ELTÉR" for e in entries) else False
            apply_entries(entries, home, self.path, replace)
            if p.desktop == "hyprland":
                info("Ellenőrizd, hogy a telepített Hyprland verzió a Lua profilhoz illeszkedik (0.55+).")
            if p.desktop == "xfce4":
                info("A Conky autostartot csak a grafikus munkamenet tesztelése után állítsd be.")
        return True

    def step(self, key):
        p = self.plan
        if key == "native":
            self.call(["sudo", "-v"])
            cmd = ["sudo", "pacman", "-Syu", "--needed", "--", *native_packages(p)]
            # Do not silently drop renamed/missing packages or use pacman -Sy alone.
            self.call(cmd)
            # Pacman can return normally when the user declines a transaction.
            present = set(output("pacman", "-Qq").splitlines())
            missing = [pkg for pkg in native_packages(p) if pkg not in present]
            if missing:
                raise Stop("Nem települt minden kiválasztott csomag: " + ", ".join(missing))
        elif key in ("amd", "nvidia"):
            helper = "radeon-script.sh" if key == "amd" else "nvidia-script.sh"
            args = [] if key == "amd" else ["--driver", p.nvidia]
            self.call(script(SCRIPTS, helper, *args))
            if not yes("A konkrét GPU, kernel és csomagok kompatibilitását ellenőrizted; telepítsük?"):
                return False
            self.call(["sudo", "bash", SCRIPTS / helper, *args, "--confirm-compatible", "--apply"])
            expected = ["mesa", "vulkan-radeon", "linux-firmware-amdgpu"] if key == "amd" else [p.nvidia, "nvidia-utils"]
            if any(not installed(pkg) for pkg in expected):
                raise Stop("A választott GPU-driver csomagjai nem települtek teljesen.")
        elif key.startswith("aur:"):
            return self.aur(key.split(":", 1)[1])
        elif key == "desktop":
            return self.desktop()
        elif key == "display":
            display_guard(p.manager)
            self.call(["sudo", "systemctl", "enable", p.manager + ".service"])
            if output("systemctl", "get-default") != "graphical.target":
                if yes("Az alapértelmezett rendszerindítás nem grafikus. Átállítsuk graphical.target-re?", True):
                    self.call(["sudo", "systemctl", "set-default", "graphical.target"])
                else:
                    info("A grafikus belépést kézzel kell indítanod, amíg az alapértelmezett target nem grafikus.")
            info("A szolgáltatást nem indítottuk el; a grafikus target következő indításakor lép életbe.")
        elif key == "trim":
            self.call(["lsblk", "-D"])
            if not yes("A meghajtód támogatja a TRIM-et, engedélyezzük az időzítőt?"):
                return False
            self.call(["sudo", "systemctl", "enable", "fstrim.timer"])
        elif key == "tf":
            args = ["--system"] + ([] if p.browser else ["--no-browser"])
            self.call(script(PYTHON, "install.sh", "--dry-run", *args))
            self.call(script(PYTHON, "install.sh", "--apply", *args))
            self.call(script(PYTHON, "install.sh", "--check", *([] if p.browser else ["--no-browser"])))
        elif key == "echo":
            self.call(script(REPO / "apps/echo-vlc", "install.sh", "--dry-run"))
            self.call(script(REPO / "apps/echo-vlc", "install.sh", "--apply"))
            self.call(script(REPO / "apps/echo-vlc", "start.sh", "--check"))
        elif key == "care":
            self.call(script(REPO / "apps/endeavour-care", "start.sh", "--check"))
        elif key == "inventory":
            self.call(script(INSTALLER, "backup.sh"))
            self.call(script(INSTALLER, "backup.sh", "--enable-auto"))
            self.call(script(INSTALLER, "backup.sh", "--status"))
        elif key == "check":
            # A failed unit is a diagnostic to review, not a remedial action.
            self.call(["systemctl", "--failed", "--no-pager"], allow_failure=True)
            self.call(["systemctl", "--user", "--failed", "--no-pager"], allow_failure=True)
            self.call(["git", "--no-optional-locks", "-C", REPO, "status", "--short"])
        else:
            raise Stop("Ismeretlen telepítési lépés.")
        return True

    def execute(self):
        steps = planned_steps(self.plan)
        for key in steps[len(self.completed):]:
            self.log(f"Lépés {len(self.completed) + 1}/{len(steps)}: {key}")
            if key not in {"native", "desktop", "check"}:
                decision = choose("Végrehajtás vagy megszakítás?", [
                    ("run", "Lépés végrehajtása"),
                    ("pause", "Szüneteltetés, később folytatom"),
                    ("skip", "E lépés kihagyása (külön rögzítjük)")
                ], "run")
                if decision == "pause":
                    raise Stop("Megálltunk; a lépés még nem indult el.")
                success = self.step(key) if decision == "run" else False
            else:
                if not yes("Folytatod ezt a lépést?", True):
                    raise Stop("Megálltunk; a lépés még nem indult el.")
                success = self.step(key)
            if not success:
                self.skipped.append(key)
            self.completed.append(key)
            self.save()
            self.log(f"{key}: {'kész' if success else 'kihagyva a felhasználó döntése alapján'}")
            if key == "native":
                info("Ha a teljes frissítés kernelt vagy kritikus rendszerkomponenst érintett, indokolt lehet újraindítani.")
                if not yes("Folytatod újraindítás nélkül?", True):
                    raise Stop("A csomagok telepítve. Újraindítás után indítsd újra a Quick Startot.")
        info("\n=== A kiválasztott lépések befejeződtek ===")
        if self.skipped:
            info("Kihagyott lépések: " + ", ".join(self.skipped))
        info(f"Állapot és napló: {self.path}")
        info("A rendszerindítás és a valódi grafikus működés még ellenőrizendő.")
        if self.plan.manager and "display" not in self.skipped:
            info("Újraindítás után válaszd ki a belépőképernyőn a kiválasztott munkamenetet.")
        else:
            command = {"i3": "startx /usr/bin/i3", "bspwm": "startx /usr/bin/bspwm",
                       "hyprland": "Hyprland", "xfce4": "startxfce4"}[self.plan.desktop]
            info("Kézi indítás (helyi TTY-ből, nem meglévő grafikus munkamenetből): " + command)
        info("A hálózat, helyi billentyűzet, monitor, háttérkép, időjárás/API-kulcs és bootloader/mikroprogram tényleges beállítását ellenőrizd.")
        info("A TF-alkalmazások és adatbázisaik külön telepítendők; lásd a Python Essentials README-jét.")
        if self.plan.inventory and "inventory" not in self.skipped:
            info("A repó helyét ne változtasd meg a leltáridőzítő letiltása nélkül.")
        info("Nincs automatikus újraindítás.")


def preflight():
    if os.geteuid() == 0:
        raise Stop("Normál felhasználóként futtasd, ne sudo-val.")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise Stop("Interaktív terminál szükséges.")
    if platform.freedesktop_os_release().get("ID") not in {"arch", "endeavouros"}:
        raise Stop("Csak Arch Linux és EndeavourOS támogatott.")
    if os.environ.get("XDG_CONFIG_HOME") not in (None, "", str(Path.home() / ".config")):
        raise Stop("A Keiko profilok az alapértelmezett ~/.config útvonalat igénylik.")
    for command in ("git", "pacman", "bash"):
        if not shutil.which(command):
            raise Stop(f"Hiányzó parancs: {command}")
    for path in (INSTALLER / "install.sh", SCRIPTS / "packages/base.txt",
                 PYTHON / "install.sh", REPO / "apps/echo-vlc/install.sh",
                 REPO / "apps/endeavour-care/start.sh"):
        if not path.is_file():
            raise Stop(f"Hiányos repó: {path}")
    if Path(output("git", "-C", str(REPO), "rev-parse", "--show-toplevel")).resolve() != REPO:
        raise Stop("A Quick Startot a Keiko Linux Lab klónozott repójából indítsd.")
    dirty = output("git", "--no-optional-locks", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no")
    if dirty:
        raise Stop("A nyomon követett repófájlok módosultak. Ellenőrizd és commitold a Quick Startot, majd indítsd újra.")
    return output("git", "-C", str(REPO), "rev-parse", "HEAD")


def state_root():
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return base / "keiko-quick-start"


def recent_run(root):
    for path in sorted(root.glob("run-*"), reverse=True):
        if path.is_symlink() or not path.is_dir():
            continue
        record = safe_path(path / "state.json")
        if not record.is_file():
            continue
        data = json.loads(record.read_text(encoding="utf-8"))
        if data.get("schema") != SCHEMA:
            raise Stop("Nem támogatott korábbi Quick Start állapotverzió.")
        if data["repository"] != str(REPO):
            continue
        plan = Plan(**data["plan"])
        plan.validate()
        run = Run(path, plan, data["commit"], data["completed"], data["skipped"])
        if len(run.completed) < len(planned_steps(plan)):
            private_dir(path)
            return run
        # The newest local completed run supersedes older incomplete runs.
        return None
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--resume", action="store_true")
    modes.add_argument("--new", action="store_true")
    args = parser.parse_args()
    commit = preflight()
    info("\nKeiko Linux Lab | Quick Start 1.0\n")
    info("Friss, működő Arch/EndeavourOS alaptelepítéshez; internet és sudo szükséges.")
    info("Ellenőrizd a frissítési híreket: https://archlinux.org/news/ és a szabad helyet.")
    if args.dry_run:
        show_plan(design())
        info("Előnézet: nem történt telepítés, letöltés, fájlírás vagy szolgáltatásmódosítás.")
        return
    if not shutil.which("sudo"):
        raise Stop("Hiányzik a sudo.")
    root = private_dir(state_root())
    lock_path = safe_path(root / "lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("Már fut egy Quick Start példány.") from None
        old = None if args.new else recent_run(root)
        if args.resume and old is None:
            raise Stop("Nincs folytatható telepítés.")
        if old is not None and (args.resume or yes("Félbehagyott telepítést találtam. Folytatod?", True)):
            if old.commit != commit:
                raise Stop("A repó commitja megváltozott. A régi terv helyett indíts új tervet: --new")
            show_plan(old.plan)
            info("Már elvégzett lépések: " + (", ".join(old.completed) or "nincs"))
            if yes("Folytassuk a mentett tervet?", True):
                old.execute()
            return
        plan = design()
        show_plan(plan)
        if not yes("Jóváhagyod a telepítési tervet és elkezdjük?"):
            info("Nem indítottunk telepítést.")
            return
        path = private_dir(root / ("run-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]))
        run = Run(path, plan, commit)
        run.save()
        run.execute()


if __name__ == "__main__":
    try:
        main()
    except (Stop, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"\nHiba / megállás: {exc}\nA már sikeres lépések megmaradnak. Javítás után: ./install.sh --resume", file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nMegszakítva. A mentett állapotból folytatható; az aktuális lépés részben végrehajtódhatott.", file=sys.stderr)
        sys.exit(130)
