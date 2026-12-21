#!/usr/bin/env python3
"""Check the TF dependency environment without opening apps or contacting websites."""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import pathlib
import os
import sys

# Import the exact non-stdlib functionality observed in the application sources.
MODULES = {
    "PySide6": (
        "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets",
        "PySide6.QtNetwork", "PySide6.QtTest", "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
    ),
    "pyqtgraph": ("pyqtgraph",),
    "beautifulsoup4": ("bs4",),
    "lxml": ("lxml.etree",),
    "openpyxl": ("openpyxl",),
    "pandas": ("pandas",),
    "matplotlib": ("matplotlib", "matplotlib.backends.backend_qtagg"),
    "numpy": ("numpy",),
    "psutil": ("psutil",),
    "Pillow": ("PIL.Image", "PIL.ImageTk"),
    "tinycss2": ("tinycss2",),
    "requests": ("requests",),
    "plotly": ("plotly", "plotly.graph_objects"),
    "playwright": ("playwright.sync_api",),
    "odfpy": ("odf.opendocument", "odf.table", "odf.teletype"),
    "certifi": ("certifi",),
    "truststore": ("truststore",),
}
STDLIB = ("tkinter", "sqlite3", "ssl", "zipfile")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Check Chromium executable presence; do not launch it.")
    args = parser.parse_args()
    errors = 0
    # The requirements file and installed direct versions must agree, not only
    # the transitive dependency graph reported by pip check.
    constraints = {}
    try:
        from packaging.requirements import Requirement
        for line in pathlib.Path(__file__).with_name("requirements.txt").read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                spec = Requirement(line)
                constraints[spec.name] = spec.specifier
    except Exception as exc:
        errors += 1
        print(f"HIBA requirements.txt ellenőrzés: {exc}")
    print(f"Python {sys.version.split()[0]} | {sys.executable}")
    for package, modules in MODULES.items():
        try:
            for module in modules:
                importlib.import_module(module)
            version = importlib.metadata.version(package)
            specifier = constraints.get(package)
            if specifier and not specifier.contains(version, prereleases=True):
                raise ValueError(f"{version} nem felel meg a követelménynek: {specifier}")
        except Exception as exc:
            errors += 1
            print(f"HIBA {package}: {exc}")
        else:
            print(f"OK   {package}: {version}")
    for module in STDLIB:
        try:
            importlib.import_module(module)
        except Exception as exc:
            errors += 1
            print(f"HIBA {module}: {exc}")
        else:
            print(f"OK   {module} (Python/native)")
    if args.browser:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                executable = pathlib.Path(pw.chromium.executable_path)
                if not executable.is_file() or not os.access(executable, os.X_OK):
                    raise FileNotFoundError("Playwright Chromium is not installed")
        except Exception as exc:
            errors += 1
            print(f"HIBA Playwright Chromium: {exc}")
        else:
            print("OK   Playwright Chromium: futtatható fájl megtalálható (indítás nem tesztelt)")
    else:
        print("SKIP Playwright Chromium (nem kért ellenőrzés)")
    print(f"Összesített eredmény: {errors} hiba.")
    return int(errors != 0)


if __name__ == "__main__":
    raise SystemExit(main())
