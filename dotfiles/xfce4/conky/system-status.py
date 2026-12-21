#!/usr/bin/env python3
"""Read-only, one-shot status values for XFCE Conky."""
import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess

def os_release():
    try:
        return platform.freedesktop_os_release()
    except OSError:
        return {}

def command(*args, timeout=60):
    try:
        result=subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, timeout=timeout, env={**os.environ,"LC_ALL":"C"})
        return result.returncode, result.stdout
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None, ""

def updates():
    distro=os_release()
    families={distro.get("ID",""), *distro.get("ID_LIKE","").split()}
    if "arch" in families:
        if not shutil.which("checkupdates"):
            return "Arch: N/A (checkupdates hiányzik)"
        code,output=command("checkupdates")
        if code==2:
            return "Arch: 0 csomag"
        if code==0:
            return f"Arch: {len([line for line in output.splitlines() if line.strip()])} csomag"
        return "Arch: N/A (lekérdezési hiba)"
    if families.intersection({"debian","ubuntu","linuxmint"}):
        # The default APT state path. No apt update, root, or installation.
        if not any(Path("/var/lib/apt/lists").glob("*_Packages*")):
            return "APT: nincs helyi csomagindex"
        if not shutil.which("apt"):
            return "APT: N/A"
        code,output=command("apt","list","--upgradable")
        if code!=0:
            return "APT: N/A (lekérdezési hiba)"
        lines=[line.strip() for line in output.splitlines() if line.strip() and not line.startswith("Listing")]
        # Guard the human-oriented CLI format; don't turn an unfamiliar
        # response into a false zero. APT metadata may be stale.
        if not any(line.startswith("Listing") for line in output.splitlines()) or any(not re.match(r"^[^\s/]+/[^\s]+\s+.+\[upgradable from:",line) for line in lines):
            return "APT: N/A (ismeretlen formátum)"
        return f"APT (helyi lista): {len(lines)} csomag"
    return "N/A (nem támogatott csomagkezelő)"

def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.split(":",1)[0].strip().lower()=="model name" and ":" in line:
                return line.split(":",1)[1].strip()[:35]
    except OSError:
        pass
    return platform.machine() or "N/A"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["distro","cpu-model","updates"])
    args=parser.parse_args()
    if args.mode=="distro":
        print(os_release().get("PRETTY_NAME",platform.system())[:44])
    elif args.mode=="cpu-model":
        print(cpu_model())
    else:
        print(updates())

if __name__=="__main__":
    main()
