#!/usr/bin/env python3
"""Read Linux desktop hardware and network status without privileged operations."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

SYS = Path("/sys/class")
PROC = Path("/proc")
CPU_DRIVERS = {"coretemp", "k10temp", "zenpower", "k8temp", "cpu_thermal"}
GPU_DRIVERS = {"amdgpu", "radeon", "nouveau", "i915", "xe", "nvidia"}
NA = "N/A"


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def integer(path):
    try:
        return int(read(path))
    except ValueError:
        return None


def command(*args, timeout=3):
    """Treat missing utilities, timeouts and failed commands as unavailable."""
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True,
                                timeout=timeout, check=True,
                                env={**os.environ, "LC_ALL": "C"})
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def hwmon(drivers, chip=""):
    for device in sorted((SYS / "hwmon").glob("hwmon*")):
        name = read(device / "name")
        if (chip and name == chip) or (not chip and name in drivers):
            yield device


def temperature(kind, chip=""):
    """Prefer CPU package and GPU edge sensors, not unrelated board readings."""
    values = []
    for device in hwmon(CPU_DRIVERS if kind == "cpu" else GPU_DRIVERS, chip):
        preferred = []
        fallback = []
        for sensor in sorted(device.glob("temp*_input")):
            value = integer(sensor)
            if value is None or not -40000 <= value <= 200000:
                continue
            label = read(sensor.with_name(sensor.name.replace("_input", "_label"))).lower()
            fallback.append(value / 1000)
            if (kind == "cpu" and (label.startswith("package") or label in {"tdie", "tctl"})) or (kind == "gpu" and label in {"edge", "gpu", "gpu core", "core"}):
                preferred.append(value / 1000)
        values.extend(preferred or fallback)
    if kind == "gpu" and not chip:
        for line in command("nvidia-smi", "--query-gpu=temperature.gpu",
                            "--format=csv,noheader,nounits").splitlines():
            try:
                value = float(line)
                if math.isfinite(value) and -40 <= value <= 200:
                    values.append(value)
            except ValueError:
                pass
    return max(values) if values else None


def temperature_text(value):
    return NA if value is None else f"{value:.0f}°C"


def gpu_fan():
    values = [value for device in hwmon(GPU_DRIVERS)
              for sensor in device.glob("fan*_input")
              if (value := integer(sensor)) is not None and value >= 0]
    return f"{max(values)} RPM" if values else NA


def cpu_frequency():
    values = [value for path in (SYS / "cpufreq").glob("policy*/scaling_cur_freq")
              if (value := integer(path)) is not None and value > 0]
    # The standard policy directory is under /sys/devices/system/cpu/cpufreq.
    if not values:
        values = [value for path in (SYS.parent / "devices/system/cpu/cpufreq").glob("policy*/scaling_cur_freq")
                  if (value := integer(path)) is not None and value > 0]
    if values:
        return f"{sum(values) / len(values) / 1000:.0f} MHz"
    mhz = [float(v) for v in re.findall(r"^cpu MHz\s*:\s*(\d+(?:\.\d+)?)", read(PROC / "cpuinfo"), re.M)]
    return f"{sum(mhz) / len(mhz):.0f} MHz" if mhz else NA


def interfaces():
    """Read counters by exact interface name; never use names as regexes."""
    result = {}
    for line in read(PROC / "net/dev").splitlines():
        if ":" not in line:
            continue
        name, fields = line.rsplit(":", 1)
        fields = fields.split()
        try:
            result[name.strip()] = (int(fields[0]), int(fields[8]))
        except (ValueError, IndexError):
            continue
    return result


def ip_json(*args):
    try:
        value = json.loads(command("ip", "-j", *args))
        return value if isinstance(value, list) else []
    except ValueError:
        return []


def default_interface():
    available = interfaces()
    # Prefer the lowest-metric IPv4 default, then IPv6. Point-to-point
    # defaults without a gateway are valid as well.
    for family in ("-4", "-6"):
        routes = ip_json(family, "route", "show", "default")
        ranked = [(route.get("metric", 0), route["dev"])
                  for route in routes
                  if isinstance(route, dict) and route.get("dev") in available
                  and route.get("dev") != "lo" and "linkdown" not in route.get("flags", [])
                  and isinstance(route.get("metric", 0), int)]
        if ranked:
            return min(ranked)[1]
    return None


def address(iface):
    for record in ip_json("address", "show", "dev", iface):
        for family in ("inet", "inet6"):
            for item in record.get("addr_info", []):
                if item.get("family") == family and item.get("scope") == "global":
                    return item.get("local", NA)
    return NA


def sample_network(iface, seconds):
    """Re-evaluate the default during each sample; handle resets and disconnects."""
    start_iface = iface or default_interface()
    first = interfaces().get(start_iface)
    started = time.monotonic()
    time.sleep(seconds)
    end_iface = iface or default_interface()
    second = interfaces().get(end_iface)
    elapsed = time.monotonic() - started
    if not end_iface or second is None:
        return None, None
    if start_iface != end_iface or first is None or elapsed <= 0 or any(b < a for a, b in zip(first, second)):
        return end_iface, None
    return end_iface, tuple((b - a) / elapsed for a, b in zip(first, second))


def speed(value):
    if value < 1024:
        return f"{value:.0f} B/s"
    if value < 1024 ** 2:
        return f"{value / 1024:.1f} KiB/s"
    return f"{value / 1024 ** 2:.1f} MiB/s"


def battery():
    """Report system batteries only. Weight by energy when all expose it."""
    batteries = []
    for device in (SYS / "power_supply").glob("*"):
        if (read(device / "type") != "Battery" or read(device / "scope") == "Device"
                or read(device / "present") == "0"):
            continue
        percent = integer(device / "capacity")
        if percent is None or not 0 <= percent <= 100:
            continue
        batteries.append((percent, read(device / "status"),
                          integer(device / "energy_now"), integer(device / "energy_full")))
    if not batteries:
        return None, ""
    if all(now is not None and full is not None and 0 <= now <= full and full > 0
           for _, _, now, full in batteries):
        percent = round(100 * sum(b[2] for b in batteries) / sum(b[3] for b in batteries))
    else:
        percent = round(sum(b[0] for b in batteries) / len(batteries))
    states = {b[1] for b in batteries}
    state = "Charging" if "Charging" in states else "Discharging" if "Discharging" in states else "Full" if states == {"Full"} else "Unknown"
    return percent, state


def weather():
    """Refresh the existing weather cache and display its units/status safely."""
    script = Path(__file__).with_name("weather.sh")
    command("bash", str(script), timeout=25)
    cache = Path.home() / ".cache/weather.txt"
    fields = dict(line.split(">", 1) for line in read(cache).splitlines() if ">" in line)
    if not fields.get("temp"):
        return "Nincs időjárási adat."
    unit = {"metric": "°C", "imperial": "°F", "standard": "K"}.get(fields.get("units"), "")
    try:
        old = time.time() - cache.stat().st_mtime > 7200
    except OSError:
        old = True
    wind_unit = {"metric": "m/s", "standard": "m/s", "imperial": "mph"}.get(fields.get("units"), "")
    rows = [
        f"Város: {fields.get('city', NA)[:32]}",
        f"Hőmérséklet: {fields['temp'][:20]} {unit}",
        f"Égbolt: {fields.get('description', NA)[:36]}",
    ]
    for key, label, suffix in (("humidity", "Páratartalom", "%"), ("wind", "Szél", wind_unit), ("pressure", "Légnyomás", "hPa")):
        if fields.get(key):
            rows.append(f"{label}: {fields[key][:20]} {suffix}")
    if fields.get("update"):
        rows.append("Frissítve: " + fields["update"][:25])
    if old:
        rows.append("(Régi gyorsítótár)")
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["cpu", "gpu", "fan", "frequency", "network", "battery", "cpu-block", "weather"])
    parser.add_argument("--chip", default=os.environ.get("SENSOR_CHIP", ""))
    parser.add_argument("-w", type=float, default=os.environ.get("T_WARN", "70"))
    parser.add_argument("-c", type=float, default=os.environ.get("T_CRIT", "90"))
    args = parser.parse_args()
    if args.mode in ("cpu", "gpu"):
        print(temperature_text(temperature(args.mode, args.chip)))
    elif args.mode == "cpu-block":
        value = temperature("cpu", args.chip)
        label = " " + temperature_text(value)
        color = "#999999"
        if value is not None:
            color = "#FF0000" if value >= args.c else "#FFCC00" if value >= args.w else color
        print(label, label, color, sep="\n")
        return 33 if value is not None and value >= args.c else 0
    elif args.mode == "fan":
        print(gpu_fan())
    elif args.mode == "frequency":
        print(cpu_frequency())
    elif args.mode == "network":
        iface, rates = sample_network(os.environ.get("IFACE", ""), 1)
        if not iface:
            print("Nincs aktív alapértelmezett hálózat.")
        else:
            print(f"Interfész: {iface}\nIP cím: {address(iface)}")
            print(f"↓ {speed(rates[0])}   ↑ {speed(rates[1])}" if rates else "↓ —   ↑ —")
    elif args.mode == "battery":
        percent, state = battery()
        if percent is not None:
            label = (" " if state == "Charging" else " ") + f"{percent}%"
            color = "#FF4343" if percent < 10 and state == "Discharging" else "#FFE082" if state == "Charging" else "#999999"
            print(label, label, color, sep="\n")
            return 33 if percent < 10 and state == "Discharging" else 0
    elif args.mode == "weather":
        print(weather())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
