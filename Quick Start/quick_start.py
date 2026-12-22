"""Interactive, resumable Arch/EndeavourOS post-installation coordinator."""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import asdict, dataclass, replace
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
import time
import uuid

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
INSTALLER = REPO / "installers/keiko-endeavouros"
SCRIPTS = REPO / "scripts/installation"
PYTHON = REPO / "Python Essentials"
VERSION = "1.0.2"
SCHEMA = 2
PACKAGE = re.compile(r"[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*\Z")
DESKTOPS = ("i3", "bspwm", "hyprland", "xfce4")
NVIDIA = ("nvidia-open", "nvidia-open-lts", "nvidia-open-dkms")
AUR = ("yay", "cisco-secure-client", "vmware-horizon-client", "madbfs-bin")
# A desktop font is not interchangeable with a web-only font.
EXACT_PACKAGES = {"otf-font-awesome"}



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


def missing_packages(packages):
    """Use ALPM dependency semantics; reject unexpected database failures."""
    if not packages:
        return []
    proc = subprocess.run(["pacman", "-T", *packages], capture_output=True, text=True)
    missing = proc.stdout.split()
    if proc.returncode not in (0, 127) or any(x not in packages for x in missing):
        raise Stop("A Pacman függőségellenőrzése sikertelen: " + proc.stderr.strip())
    if (proc.returncode == 0) != (not missing):
        raise Stop("A Pacman függőségellenőrzése ellentmondásos eredményt adott.")
    missing_set = set(missing)
    missing_set.update(pkg for pkg in packages if pkg in EXACT_PACKAGES and not installed(pkg))
    return [pkg for pkg in packages if pkg in missing_set]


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
    # Normalize all inherited lists, not just the i3-specific addition.
    return list(dict.fromkeys("otf-font-awesome" if x == "ttf-font-awesome" else x for x in result))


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


# These optional modules have separate execution steps, so they can be
# postponed safely without changing the critical system/desktop transaction.
OPTIONAL_MODULES = (
    ("daily", ("applications",), "Mindennapi alkalmazások (Firefox, Chromium, LibreOffice HU, VLC stb.)", True),
    ("phone", ("phone-packages",), "Telefonos eszközök (scrcpy, android-tools/ADB)", True),
    ("echo", ("echo-packages", "echo"), "Echo VLC telepítése és Rofi-menüindító", True),
    ("care", ("care-packages", "care"), "Endeavour Care függőségeinek telepítése", True),
    ("tf", ("tf",), "Python Essentials a TF-programokhoz", True),
    ("trim", ("trim",), "Heti fstrim.timer (csak TRIM-et támogató SSD esetén)", False),
    ("inventory", ("inventory",), "Napi privát automatikus rendszerleltár", True),
)


def optional_choice(question, keys, postponed, default_now=False):
    """Selecting later keeps the corresponding steps in the plan."""
    decision = choose(question, [
        ("now", "Most végrehajtjuk"),
        ("later", "Később – a kihagyott lépések között megjegyezzük"),
        ("no", "Nem kérem ebbe a tervbe"),
    ], "now" if default_now else "no")
    if decision == "later":
        postponed.extend(keys)
    return decision != "no"


def aur_candidates(plan=None):
    """Only offer known, not yet selected and not installed AUR packages."""
    selected = set(plan.aur) if plan is not None else set()
    return [pkg for pkg in AUR if pkg not in selected and not (
        shutil.which("yay") if pkg == "yay" else installed(pkg))]


def design(postponed=None):
    if postponed is None:
        postponed = []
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
    choices = {}
    for field, keys, question, default_now in OPTIONAL_MODULES[:5]:
        choices[field] = optional_choice(question, keys, postponed, default_now)
    daily, phone, echo, care, tf = (choices[name] for name in ("daily", "phone", "echo", "care", "tf"))
    browser = tf and yes("Playwright Chromium a TF fordulóletöltőhöz? (jelentős letöltés)", True)
    info("\n=== Opcionális AUR csomagok ===")
    info("Nem hivatalos csomagforrás. Mindegyiknél külön forráskód-ellenőrzés szükséges.")
    aur = [pkg for pkg in aur_candidates()
           if optional_choice(f"AUR: {pkg}", ("aur:" + pkg,), postponed)]
    if any(pkg != "yay" for pkg in aur) and not shutil.which("yay") and "yay" not in aur:
        info("A kiválasztott AUR alkalmazások függőségeihez yay szükséges.")
        if optional_choice("A yay ellenőrzött telepítését is felvegyük a tervbe?",
                           ("aur:yay",), postponed):
            aur.insert(0, "yay")
        else:
            info("A yay nélkül az AUR alkalmazásokat csak külön jóváhagyott yay-telepítés után lehet telepíteni.")
    for field, keys, question, default_now in OPTIONAL_MODULES[5:]:
        choices[field] = optional_choice(question, keys, postponed, default_now)
    trim, inventory = choices["trim"], choices["inventory"]
    plan = Plan(desktop, daily, audio, manager, microcode, intel, amd, nvidia, phone, echo, care, tf, browser, aur, trim, inventory)
    plan.validate()
    return plan


def system_packages():
    return ["python", "git", "base-devel", "pciutils"]


def visual_packages(p):
    # Keep desktop/session dependencies ahead of non-visual applications.
    base = read_packages(SCRIPTS / "packages/base.txt")
    apps = read_packages(SCRIPTS / "packages/applications.txt")
    if p.desktop == "i3":
        desktop = [x for x in read_packages(INSTALLER / "packages/repo-explicit.txt") if x not in apps]
        desktop += ["xorg-server", "xorg-xinit", "xorg-xsetroot", "xorg-setxkbmap",
                    "lm_sensors", "papirus-icon-theme", "otf-font-awesome", "xdg-user-dirs",
                    "firefox"]
    elif p.desktop in {"bspwm", "hyprland"}:
        desktop = read_packages(REPO / "dotfiles" / p.desktop / "packages-arch.txt")
        if p.desktop == "bspwm":
            desktop += ["xorg-server", "xorg-xinit", "polkit-gnome", "feh", "dex", "xdg-user-dirs"]
    else:
        desktop = ["xfce4-session", "xfce4-panel", "xfce4-settings", "xfdesktop", "xfwm4",
                   "xfce4-appfinder", "xfce4-terminal", "xfce4-power-manager", "xfce4-notifyd",
                   "thunar", "tumbler", "xorg-server", "xorg-xinit", "conky", "fastfetch",
                   "noto-fonts", "ttf-nerd-fonts-symbols", "iproute2", "playerctl",
                   "polkit-gnome", "xdg-user-dirs"]
    packages = base + ["mesa", "linux-firmware", "polkit", "xdg-utils", "fontconfig",
                       "otf-font-awesome", "papirus-icon-theme"] + desktop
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
    return list(dict.fromkeys(x for x in packages if x not in system_packages()))


def application_groups(p):
    groups = {}
    if p.daily:
        groups["applications"] = read_packages(SCRIPTS / "packages/applications.txt") + ["vlc-plugins-all"]
    if p.phone:
        groups["phone-packages"] = ["scrcpy", "android-tools"]
    if p.echo:
        groups["echo-packages"] = ["vlc", "vlc-plugins-all", "ffmpeg", "deno", "python-pip", "xcb-util-cursor"]
    if p.care:
        groups["care-packages"] = ["pyside6", "pacman-contrib", "polkit", "util-linux", "procps-ng",
                                   "coreutils", "findutils", "systemd"]
    return groups


def native_packages(p):
    packages = system_packages() + visual_packages(p)
    for group in application_groups(p).values():
        packages.extend(group)
    return list(dict.fromkeys(packages))


def script(folder, name, *args):
    return ["bash", str(folder / name), *args]


def planned_steps(p):
    # Full upgrade first; visual changes become usable before lengthy app builds.
    steps = ["system", "visual-packages", "desktop", "refresh-desktop"]
    if p.manager:
        steps.append("display")
    if p.amd:
        steps.append("amd")
    if p.nvidia:
        steps.append("nvidia")
    steps.extend(application_groups(p))
    if p.tf:
        steps.append("tf")
    if p.echo:
        steps.append("echo")
    if p.care:
        steps.append("care")
    # Explicit yay selection always precedes dependent targets, even in old plans.
    if "yay" in p.aur:
        steps.append("aur:yay")
    steps.extend("aur:" + pkg for pkg in p.aur if pkg != "yay")
    if p.trim:
        steps.append("trim")
    if p.inventory:
        steps.append("inventory")
    steps.append("check")
    return steps


def legacy_steps(p):
    """1.0 ordering, only for validating and migrating existing state."""
    steps = ["native"]
    if p.amd:
        steps.append("amd")
    if p.nvidia:
        steps.append("nvidia")
    steps.extend("aur:" + pkg for pkg in p.aur)
    steps.append("desktop")
    for flag, key in ((p.manager, "display"), (p.trim, "trim"), (p.tf, "tf"),
                      (p.echo, "echo"), (p.care, "care"), (p.inventory, "inventory")):
        if flag:
            steps.append(key)
    return steps + ["check"]


LABELS = {
    "system": "Teljes rendszerfrissítés és alapcsomagok",
    "visual-packages": "Vizuális és asztali csomagok",
    "desktop": "Asztali dotfile-ok (mentéssel)",
    "refresh-desktop": "Asztali környezet frissítése",
    "display": "Grafikus bejelentkezés engedélyezése",
    "amd": "AMD grafikus driver", "nvidia": "NVIDIA grafikus driver",
    "applications": "Mindennapi alkalmazások", "phone-packages": "Telefonos eszközök",
    "echo-packages": "Echo VLC csomagfüggőségek", "care-packages": "Endeavour Care csomagfüggőségek",
    "tf": "Python Essentials", "echo": "Echo VLC", "care": "Endeavour Care",
    "trim": "TRIM időzítő", "inventory": "Rendszerleltár", "check": "Végső ellenőrzés",
}


def label(key):
    return LABELS.get(key, "AUR: " + key.split(":", 1)[-1])


def prerequisites(key, plan):
    # Only genuine dependencies should block other work after a skip.
    if key == "system":
        return []
    requirements = ["system"]
    if key == "desktop":
        requirements.append("visual-packages")
    if key == "refresh-desktop":
        requirements.extend(["visual-packages", "desktop"])
    if key == "display":
        requirements.append("visual-packages")
    if key in {"echo", "care"}:
        requirements.append(key + "-packages")
    return requirements


def show_plan(p, postponed=()):
    info("\n=== Telepítési terv ===")
    info("Asztali profil: " + p.desktop)
    info("Grafikus bejelentkezés: " + (p.manager or "kézi indítás / meglévő kezelő"))
    info("Lépések (a megjelenés elsőbbséget élvez):")
    for i, key in enumerate(planned_steps(p), 1):
        info(f"  {i:2}. {label(key)}" + (" [KÉSŐBBRE HALASZTVA]" if key in postponed else ""))
    info("Hivatalos csomagok a teljes tervben (a halasztott lépéseket is beleértve):")
    info("  " + " ".join(native_packages(p)))
    if p.amd:
        info("AMD: a repó Radeon telepítője külön előnézettel.")
    if p.nvidia:
        info("NVIDIA: " + p.nvidia + " a repó NVIDIA telepítőjével, külön ellenőrzéssel.")
    if p.tf:
        info("Python Essentials: saját hivatalos natív csomaglistája + izolált TF venv" +
             (" + Playwright Chromium" if p.browser else ", Chromium nélkül"))
    if p.aur:
        info("AUR: " + ", ".join(p.aur) + " (yay függőségfeloldással, kézi forrásellenőrzéssel)")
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
    def __init__(self, path, plan, commit, completed=None, skipped=None,
                 blocked=None, deferred=None, failures=None):
        self.path, self.plan, self.commit = path, plan, commit
        self.completed = list(completed or [])
        self.skipped = list(skipped or [])
        self.blocked = dict(blocked or {})
        self.deferred = dict(deferred or {})
        self.failures = dict(failures or {})
        self.migrated = False
        self.extended = False
        ordered = planned_steps(plan)
        terminal = self.completed + self.skipped + list(self.blocked) + list(self.deferred)
        if (len(terminal) != len(set(terminal)) or any(k not in ordered for k in terminal)
                or any(k not in ordered for k in self.failures)
                or any(k != "refresh-desktop" for k in self.deferred)
                or "system" in self.skipped or "system" in self.blocked):
            raise Stop("Sérült folytatási állapot.")
        if any(not isinstance(v, str) for d in (self.blocked, self.deferred, self.failures) for v in d.values()):
            raise Stop("Sérült folytatási állapot.")

    def remaining(self):
        terminal = set(self.completed) | set(self.skipped) | self.blocked.keys() | self.deferred.keys()
        return [k for k in planned_steps(self.plan) if k not in terminal]

    def retryable(self):
        retry = set(self.skipped) | self.blocked.keys() | self.deferred.keys()
        return [k for k in planned_steps(self.plan) if k in retry]

    def save(self):
        atomic(self.path / "state.json", (json.dumps({
            "schema": SCHEMA, "repository": str(REPO), "commit": self.commit,
            "plan": asdict(self.plan), "completed": self.completed, "skipped": self.skipped,
            "blocked": self.blocked, "deferred": self.deferred, "failures": self.failures
        }, ensure_ascii=False, indent=2) + "\n").encode())

    def clear_outcome(self, key):
        for entries in (self.completed, self.skipped):
            if key in entries:
                entries.remove(key)
        self.blocked.pop(key, None)
        self.deferred.pop(key, None)
        self.failures.pop(key, None)

    def report(self):
        info("\n=== Telepítési összesítő ===")
        info(f"Sikeres: {len(self.completed)} | Kihagyott: {len(self.skipped)} | "
             f"Függőség miatt elhalasztott: {len(self.blocked)} | "
             f"Későbbi aktiválás: {len(self.deferred)} | Függőben: {len(self.remaining())} | "
             f"Rögzített hibák: {len(self.failures)}")
        for key in planned_steps(self.plan):
            if key in self.completed:
                status = "SIKERES"
            elif key in self.skipped:
                status = "KIHAGYVA"
            elif key in self.blocked:
                status = "BLOKKOLVA: " + self.blocked[key]
            elif key in self.deferred:
                status = "ELHALASZTVA: " + self.deferred[key]
            else:
                status = "FÜGGŐBEN"
            if key in self.failures:
                status += " (utolsó hiba: " + self.failures[key] + ")"
            info(f"  {label(key)}: {status}")
        omitted = [pkg for pkg in AUR if pkg not in self.plan.aur]
        if omitted:
            info("AUR-csomagok a mentett terven kívül (esetleg már telepítve): " + ", ".join(omitted))
        omitted_modules = [label(keys[0]) for field, keys, _, _ in OPTIONAL_MODULES
                           if not getattr(self.plan, field)]
        if omitted_modules:
            info("A mentett tervből kimaradt opcionális modulok: " + ", ".join(omitted_modules))
        if self.remaining():
            info("Folytatás: ./install.sh --resume")
        if self.retryable() or omitted or omitted_modules:
            info("Kihagyott/elhalasztott és korábban nem választott opcionális lépések: ./install.sh --retry-skipped")
        info(f"Állapot és napló: {self.path}")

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

    def verify_current_system(self):
        # A declined sysupgrade can exit with status 0. Check the synced DB.
        proc = subprocess.run(["pacman", "-Qu"], capture_output=True, text=True)
        if proc.returncode not in (0, 1) or proc.stderr.strip():
            raise Stop("Nem ellenőrizhető a teljes rendszerfrissítés: " + proc.stderr.strip())
        if proc.stdout.strip():
            raise Stop("A rendszerfrissítés nem teljes: " + ", ".join(proc.stdout.splitlines()[:12]))

    def install_native(self, packages):
        self.call(["sudo", "-v"])
        # Keep each transaction a full upgrade (also safe on a later resume).
        self.call(["sudo", "pacman", "-Syu", "--needed", "--", *packages])
        missing = missing_packages(packages)
        if missing:
            raise Stop("Nem települt minden kiválasztott csomag: " + ", ".join(missing))
        self.verify_current_system()

    def install_yay(self):
        # Bootstrap only yay with the existing explicit source-review helper.
        # Its dependencies are available from the official repositories.
        if shutil.which("yay"):
            info("A yay már elérhető.")
            return True
        self.verify_current_system()
        helper = SCRIPTS / "aur-package-installer.sh"
        area = private_dir(self.path / ("aur-yay-" + uuid.uuid4().hex[:8]))
        self.call(["bash", helper, "--fetch", "yay", "--directory", area])
        if not yes("Letölthetjük a yay AUR forrását ellenőrzéshez?"):
            return False
        self.call(["bash", helper, "--fetch", "yay", "--directory", area, "--apply"])
        entries = [p for p in area.iterdir() if p.is_dir() and not p.is_symlink()]
        if len(entries) != 1:
            raise Stop("Nem azonosítható a yay AUR checkout.")
        checkout = entries[0]
        info(f"Másik terminálban ellenőrizd a PKGBUILD-et és minden fájlt:\n  cd {shlex.quote(str(checkout))}")
        if input("Ha mindent ellenőriztél és jóváhagyod, írd be: ELLENORIZTEM (egyébként kihagyás): ").strip() != "ELLENORIZTEM":
            return False
        self.call(["bash", helper, "--build", checkout, "--reviewed", "--install"])
        self.call(["bash", helper, "--build", checkout, "--reviewed", "--install", "--apply"])
        if not shutil.which("yay"):
            raise Stop("A yay nem települt.")
        return True

    def aur(self, pkg):
        if pkg == "yay":
            return self.install_yay()
        if installed(pkg):
            info(f"{pkg} már telepítve van.")
            return True
        if not shutil.which("yay"):
            info("A yay hiányzik; szükséges az AUR-függőségek feloldásához.")
            if not yes("Felajánljuk a yay ellenőrzött telepítését?", False):
                return False
            if not self.install_yay():
                return False
        self.verify_current_system()
        info("A yay a hivatalos és AUR függőségeket is feloldja.")
        info("A diff és szerkesztési menüben minden célcsomagot és AUR-függőséget nézz át (All/A).")
        info("Ha valamelyik forrásban nem bízol, szakítsd meg a yay futását.")
        if not yes(f"Indítsuk a(z) {pkg} ellenőrzött yay telepítését?"):
            return False
        self.call(["yay", "-S", "--needed", "--confirm", "--cleanmenu", "--diffmenu", "--editmenu",
                   "--noanswerclean", "--noanswerdiff", "--noansweredit", "--", pkg])
        # Do not mistake a declined transaction or partial build for success.
        if not installed(pkg):
            raise Stop(f"Az AUR-csomag nem települt: {pkg}")
        return True

    def start_visual_tool(self, name, cmd):
        """Offer to start a missing visual component without killing other sessions."""
        if not shutil.which(name):
            return
        proc = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", name],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if proc.returncode == 0:
            info(f"{name} már fut; nem indítunk második példányt.")
            return
        if proc.returncode != 1:
            raise Stop(f"Nem ellenőrizhető a(z) {name} folyamat.")
        if not yes(f"Indítsuk el a Keiko {name} vizuális elemet most?", True):
            return
        path = safe_path(self.path / (name + "-visual.log"))
        fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        self.log("$ " + shlex.join(str(x) for x in cmd))
        with os.fdopen(fd, "ab") as stream:
            child = subprocess.Popen([str(x) for x in cmd], stdin=subprocess.DEVNULL,
                                     stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = child.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            info(f"{name} elindult (napló: {path})")
        else:
            if code:
                raise Stop(f"{name} nem indult el ({code}); napló: {path}")
            info(f"{name} indítóparancsa befejeződött (napló: {path})")

    def refresh_desktop(self):
        """Refresh only the selected, reachable session; never log out."""
        p = self.plan
        env = os.environ
        home = Path.home()
        config = home / ".config"
        if p.desktop == "i3" and env.get("DISPLAY") and shutil.which("i3-msg"):
            probe = subprocess.run(["i3-msg", "-t", "get_version"], capture_output=True, text=True)
            if probe.returncode == 0:
                target = config / "i3/config"
                self.call(["i3", "-C", "-c", target])
                self.log("$ i3-msg reload")
                result = subprocess.run(["i3-msg", "reload"], capture_output=True, text=True)
                self.log(result.stdout.strip() or result.stderr.strip() or f"Kilépési kód: {result.returncode}")
                reply = json.loads(result.stdout) if result.returncode == 0 else []
                if (not isinstance(reply, list) or not reply
                        or not all(isinstance(item, dict) and item.get("success") for item in reply)):
                    raise Stop("Az i3 konfiguráció újratöltése sikertelen.")
                # A session started with an explicit different config may not switch.
                loaded = json.loads(output("i3-msg", "-t", "get_version")).get("loaded_config_file_name")
                if loaded and Path(loaded).resolve() != target.resolve() and loaded in {
                        "/etc/i3/config", "/etc/xdg/i3/config"}:
                    info("Az i3 a rendszer alapértelmezett konfigurációját használja.")
                    if yes("Megpróbáljuk az i3 helyben újraindítását? (Ablakok megmaradnak, elrendezés változhat.)"):
                        self.call(["i3-msg", "restart"])
                        for _ in range(10):
                            time.sleep(0.3)
                            try:
                                loaded = json.loads(output("i3-msg", "-t", "get_version")).get("loaded_config_file_name")
                            except (OSError, ValueError, subprocess.SubprocessError):
                                continue
                            if loaded and Path(loaded).resolve() == target.resolve():
                                break
                if not loaded or Path(loaded).resolve() != target.resolve():
                    return "Az i3 másik konfigurációt használ; a Keiko profil a következő bejelentkezéskor tölthető be."
                info("Az i3 konfiguráció és i3bar újratöltve.")
                if (config / "conky/start.sh").is_file():
                    self.start_visual_tool("conky", ["bash", config / "conky/start.sh"])
                return True
        elif p.desktop == "bspwm" and env.get("DISPLAY") and shutil.which("bspc"):
            probe = subprocess.run(["bspc", "query", "-M"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if probe.returncode == 0:
                target = config / "bspwm/bspwmrc"
                self.call(["bash", "-n", target])
                # This profile accepts 'manual': update settings without resetting desktops.
                self.call(["bash", target, "manual"])
                info("A bspwm ablakbeállításai frissültek. A Polybar --reload módban követi a saját konfigurációját.")
                if (config / "polybar/launch.sh").is_file():
                    self.start_visual_tool("polybar", ["bash", config / "polybar/launch.sh"])
                info("Az esetleg más konfigurációval indított panel/gyorsbillentyűk a következő belépéskor frissülnek.")
                return True
        elif p.desktop == "hyprland" and env.get("WAYLAND_DISPLAY") and env.get("HYPRLAND_INSTANCE_SIGNATURE") and shutil.which("hyprctl"):
            probe = subprocess.run(["hyprctl", "version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if probe.returncode == 0:
                self.call(["hyprctl", "reload"])
                errors = output("hyprctl", "configerrors")
                if errors.strip():
                    raise Stop("Hyprland konfigurációs hiba: " + errors)
                info("A Hyprland konfiguráció újratöltve. Az esetleg más konfigurációval futó Waybar a következő belépéskor frissül.")
                if (config / "waybar/config").is_file() and (config / "waybar/style.css").is_file():
                    self.start_visual_tool("waybar", ["waybar", "-c", config / "waybar/config",
                                                     "-s", config / "waybar/style.css"])
                return True
        elif p.desktop == "xfce4" and env.get("DISPLAY") and "xfce" in (
                env.get("XDG_CURRENT_DESKTOP", "") + ":" + env.get("DESKTOP_SESSION", "")).lower():
            # XFCE's shipped profile is only Conky/Fastfetch, not a custom panel/theme.
            if not shutil.which("xfce4-panel"):
                raise Stop("Az XFCE panel nem érhető el.")
            self.call(["xfce4-panel", "--restart"])
            if shutil.which("xfdesktop"):
                self.call(["xfdesktop", "--reload"])
            info("Az XFCE panel és asztal frissítve.")
            if (config / "conky/start.sh").is_file():
                self.start_visual_tool("conky", ["bash", config / "conky/start.sh"])
            return True
        return "Nincs aktív, megfelelő grafikus munkamenet; a profil a következő belépéskor használható."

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
        if key == "system":
            self.install_native(system_packages())
        elif key == "visual-packages":
            self.install_native(visual_packages(p))
        elif key in application_groups(p):
            self.install_native(application_groups(p)[key])
        elif key == "refresh-desktop":
            return self.refresh_desktop()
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

    def error_menu(self, key):
        options = [("retry", "Újrapróbálás")]
        if key != "system":
            options.append(("skip", "Hibás lépés kihagyása és folytatás"))
        options.extend([("log", "Hibanapló megtekintése"),
                        ("shell", "Parancssor megnyitása kézi javításhoz"),
                        ("pause", "Megállás, állapot mentése")])
        while True:
            decision = choose(f"Hogyan folytassuk? ({label(key)})", options, "pause")
            if decision == "log":
                for path, limit in ((self.path / "run.log", 60), (Path("/var/log/pacman.log"), 25)):
                    try:
                        with path.open(encoding="utf-8", errors="replace") as stream:
                            info(f"--- {path} ---")
                            info("".join(deque(stream, maxlen=limit)).rstrip())
                    except OSError as exc:
                        info(f"Napló nem olvasható: {exc}")
            elif decision == "shell":
                info("Normál felhasználói Bash parancssor. Visszatérés: exit")
                self.call(["bash", "-i"], cwd=REPO, allow_failure=True)
                # The running Python code must not continue with changed source files.
                if preflight() != self.commit:
                    raise Stop("A forrás megváltozott. Indítsd újra a Quick Startot --resume kapcsolóval.")
            else:
                return decision

    def execute(self, retry_only=False):
        steps = planned_steps(self.plan)
        selected = self.retryable() if retry_only else self.remaining()
        for key in selected:
            self.log(f"Lépés {steps.index(key) + 1}/{len(steps)}: {label(key)}")
            needed = [dep for dep in prerequisites(key, self.plan) if dep not in self.completed]
            if key.startswith("aur:") and key != "aur:yay" and not installed(key.split(":", 1)[1]):
                if "aur:yay" in steps and not shutil.which("yay"):
                    needed.append("aur:yay")
            if needed:
                self.clear_outcome(key)
                self.blocked[key] = ", ".join(label(dep) for dep in needed)
                self.save()
                self.log(f"{key}: függőség miatt elhalasztva ({self.blocked[key]})")
                continue
            options = [("run", "Lépés végrehajtása")]
            if key != "system":
                options.append(("skip", "Lépés kihagyása"))
            options.append(("pause", "Szüneteltetés, később folytatom"))
            decision = choose("Végrehajtás?", options, "run")
            if decision == "pause":
                self.report()
                raise Stop("Megálltunk; a lépés még nem indult el.")
            prior_failure = self.failures.get(key)
            self.clear_outcome(key)
            self.save()  # a retry interrupted mid-step becomes pending, not successful
            if decision == "skip":
                self.skipped.append(key)
                if prior_failure:
                    self.failures[key] = prior_failure
            else:
                while True:
                    try:
                        result = self.step(key)
                        if result is False and key == "system":
                            raise Stop("Az alapvető rendszerfrissítés nem hagyható ki.")
                    except (Stop, OSError, ValueError, subprocess.SubprocessError) as exc:
                        self.failures[key] = str(exc)
                        self.save()
                        self.log(f"[HIBA] {label(key)}: {exc}")
                        decision = self.error_menu(key)
                        if decision == "retry":
                            continue
                        if decision == "skip" and key != "system":
                            self.skipped.append(key)
                            break
                        self.report()
                        raise Stop("Megálltunk; az aktuális lépés a javítás után folytatható.") from exc
                    else:
                        self.failures.pop(key, None)
                        if result is True:
                            self.completed.append(key)
                        elif isinstance(result, str):
                            self.deferred[key] = result
                        else:
                            self.skipped.append(key)
                        break
            self.save()
            if key in self.completed:
                self.log(f"{key}: sikeres")
            elif key in self.deferred:
                self.log(f"{key}: elhalasztva ({self.deferred[key]})")
            else:
                self.log(f"{key}: kihagyva a felhasználó döntése alapján")
            if key == "system" and key in self.completed:
                info("Ha a teljes frissítés kernelt vagy kritikus rendszerkomponenst érintett, indokolt lehet újraindítani.")
                if not yes("Folytatod újraindítás nélkül?", True):
                    raise Stop("A csomagok telepítve. Újraindítás után indítsd újra a Quick Startot.")
        self.report()
        if self.plan.manager and "display" in self.completed:
            info("A következő grafikus bejelentkezésnél válaszd ki a kiválasztott munkamenetet.")
        else:
            command = {"i3": "startx /usr/bin/i3", "bspwm": "startx /usr/bin/bspwm",
                       "hyprland": "Hyprland", "xfce4": "startxfce4"}[self.plan.desktop]
            info("Kézi indítás (helyi TTY-ből, nem meglévő grafikus munkamenetből): " + command)
        info("A valódi grafikus működést, hálózatot, monitort, helyi billentyűzetet és háttérképet ellenőrizd.")
        if self.plan.inventory and "inventory" in self.completed:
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


def recent_run(root, include_finished=False):
    for path in sorted(root.glob("run-*"), reverse=True):
        if path.is_symlink() or not path.is_dir():
            continue
        record = safe_path(path / "state.json")
        if not record.is_file():
            continue
        private_dir(path)
        data = json.loads(record.read_text(encoding="utf-8"))
        if data.get("repository") != str(REPO):
            continue
        schema = data.get("schema")
        if schema not in (1, SCHEMA):
            raise Stop("Nem támogatott Quick Start állapotverzió.")
        plan = Plan(**data["plan"])
        plan.validate()
        if schema == 1:
            old_order = legacy_steps(plan)
            done, skipped = data["completed"], data["skipped"]
            if (done != old_order[:len(done)] or len(set(skipped)) != len(skipped)
                    or any(key not in done or key in {"native", "desktop", "check"} for key in skipped)):
                raise Stop("Sérült 1.0 folytatási állapot.")
            # Keep the original choices and completed independent tasks.
            # The old combined package transaction must be rechecked in new phases.
            completed = [key for key in planned_steps(plan)
                         if key in done and key not in skipped and key != "check"]
            run = Run(path, plan, data["commit"], completed,
                      [key for key in skipped if key in planned_steps(plan)])
            run.migrated = True
        else:
            run = Run(path, plan, data["commit"], data["completed"], data["skipped"],
                      data["blocked"], data["deferred"], data["failures"])
        # The newest local run supersedes older incomplete runs.
        return run if include_finished or run.remaining() else None
    return None


def offer_omitted_options(run):
    """Extend an old/complete plan only on explicit request; do not write yet.

    In 1.0.1, a 'no' in the initial wizard removed the step entirely.
    Recover those optional choices without re-running successful tasks.
    """
    apps = [(field, question) for field, _, question, _ in OPTIONAL_MODULES
            if not getattr(run.plan, field)]
    aur = aur_candidates(run.plan)
    if not apps and not aur:
        return
    info("\n=== Korábban nem választott opcionális lehetőségek ===")
    for _, question in apps:
        info("  " + question)
    for pkg in aur:
        info("  AUR: " + pkg)
    if not yes("Szeretnél ezekből is hozzáadni a mentett tervhez?", not run.retryable()):
        return
    updates = {}
    for field, question in apps:
        if yes(f"Felvesszük a tervbe: {question}?"):
            updates[field] = True
            if field == "tf":
                updates["browser"] = yes("Playwright Chromium a TF fordulóletöltőhöz?", True)
    selected = [pkg for pkg in aur if yes(f"Felvesszük a tervbe: AUR {pkg}?")]
    if selected:
        updates["aur"] = list(run.plan.aur) + selected
    if not updates:
        return
    previous_steps = set(planned_steps(run.plan))
    new_plan = replace(run.plan, **updates)
    new_plan.validate()
    added = [key for key in planned_steps(new_plan) if key not in previous_steps]
    run.plan = new_plan
    # Mark new entries as postponed, so retry-only can run them and never
    # selects successfully completed tasks from the previous plan.
    run.skipped.extend(added)
    run.extended = True
    info("Hozzáadott lépések: " + ", ".join(label(key) for key in added))


def accept_saved_run(run, commit):
    """Review version changes explicitly, retain successful work, archive old state."""
    changed = run.commit != commit
    if changed:
        info("A repó commitja változott a mentett terv óta.")
        info(f"  Korábbi: {run.commit}\n  Jelenlegi: {commit}")
        if re.fullmatch(r"[a-fA-F0-9]{40,64}", run.commit):
            try:
                info(output("git", "-C", str(REPO), "diff", "--stat", run.commit, commit, "--"))
            except subprocess.SubprocessError:
                info("A korábbi commit változáslistája nem érhető el.")
        info("Csak ellenőrzött, tiszta és commitolt forrással folytass.")
        info("A kész lépések nem futnak újra automatikusan; teljes újraellenőrzéshez --new.")
    if run.migrated:
        info("1.0 állapot átvétele: a régi csomagtranzakciót az új szakaszokban újra ellenőrizzük.")
        info("A többi sikeres lépés és a korábbi választások megmaradnak.")
    if run.extended:
        info("A tervet a most kiválasztott opcionális lépésekkel bővítjük.")
    show_plan(run.plan)
    run.report()
    if not yes("Jóváhagyod a mentett terv folytatását az aktuális forrással?", not (changed or run.migrated or run.extended)):
        return False
    if changed or run.migrated or run.extended:
        record = safe_path(run.path / "state.json")
        backup = run.path / ("state-before-" + uuid.uuid4().hex[:12] + ".json")
        atomic(backup, record.read_bytes())
        run.log(f"Állapot átvétele: {run.commit} → {commit}; mentés: {backup.name}")
        run.commit = commit
        run.migrated = False
        run.extended = False
        run.save()
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--resume", action="store_true")
    modes.add_argument("--retry-skipped", action="store_true")
    modes.add_argument("--new", action="store_true")
    args = parser.parse_args()
    commit = preflight()
    info(f"\nKeiko Linux Lab | Quick Start {VERSION}\n")
    info("Friss, működő Arch/EndeavourOS alaptelepítéshez; internet és sudo szükséges.")
    info("Ellenőrizd a frissítési híreket: https://archlinux.org/news/ és a szabad helyet.")
    if args.dry_run:
        postponed = []
        show_plan(design(postponed), postponed)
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
        old = None if args.new else recent_run(root, include_finished=True)
        if args.resume or args.retry_skipped:
            if old is None:
                raise Stop("Nincs mentett telepítés.")
            if args.resume and not old.remaining():
                old.report()
                info("Nincs függőben lévő lépés.")
                return
            if args.retry_skipped and old.remaining():
                old.report()
                raise Stop("Először fejezd be a függőben lévő lépéseket: --resume")
            if args.retry_skipped:
                offer_omitted_options(old)
                if not old.retryable():
                    old.report()
                    info("Nincs újrapróbálható vagy újonnan kiválasztott lépés.")
                    return
            if accept_saved_run(old, commit):
                old.execute(retry_only=args.retry_skipped)
            return
        if old is not None and (old.remaining() or old.retryable()):
            if old.remaining():
                decision = choose("Félbehagyott telepítést találtam.", [
                    ("resume", "Mentett terv folytatása"), ("new", "Új terv"), ("exit", "Kilépés")], "resume")
            else:
                decision = choose("A legutóbbi telepítésben kihagyott/elhalasztott lépések vannak.", [
                    ("retry", "Csak a kihagyottak újrapróbálása"), ("new", "Új terv"), ("exit", "Kilépés")], "retry")
            if decision == "exit":
                return
            if decision in {"resume", "retry"}:
                if decision == "retry":
                    offer_omitted_options(old)
                if accept_saved_run(old, commit):
                    old.execute(retry_only=decision == "retry")
                return
        postponed = []
        plan = design(postponed)
        show_plan(plan, postponed)
        if not yes("Jóváhagyod a telepítési tervet és elkezdjük?"):
            info("Nem indítottunk telepítést.")
            return
        path = private_dir(root / ("run-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8]))
        run = Run(path, plan, commit, skipped=postponed)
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
