# Python Essentials

A Linux dependency setup for the Túlélők Földje (TF) companion applications,
with Arch Linux and EndeavourOS as the primary targets. The installer uses
Hungarian terminal messages. It installs dependencies, not the TF apps or
their databases, and never uses system-wide pip.

See [dependency audit](dependency-audit.md) for the actual source versions
and package evidence. This is a combined compatibility environment,
not a pinned application release or a universal desktop installer.

## Quick start

From the repository root, as your normal user:

```bash
cd "Python Essentials"
./install.sh --dry-run --system
```

On a fresh Arch/EndeavourOS system, review the plan then run:

```bash
./install.sh --apply --system
```

**Important:** Arch's native installation uses a full `pacman -Syu --needed`
transaction, not a partial upgrade. Review the package-manager prompt and
reboot if the completed system update requires it. Do not run this script
with sudo; only the explicitly requested native package manager uses sudo.

If Python, Tk and the native graphics libraries are already installed,
omit `--system`:

```bash
./install.sh --apply
./install.sh --check
```

The default environment is
`$XDG_DATA_HOME/keiko-linux-lab/tf-python/.venv` (when XDG_DATA_HOME is unset,
`~/.local/share/keiko-linux-lab/tf-python/.venv`). Python packages come
from PyPI using isolated pip, without user/global pip configuration.
The installer also downloads the Playwright-compatible Chromium into its
normal user browser-cache location, unless told otherwise. Allow several
GiB of free space for Qt, scientific libraries, browser binaries and caches.
The exact size depends on platform and versions.

## Run existing applications

Activate the common environment before starting programs. With the default
XDG path:

```bash
source "${XDG_DATA_HOME:-$HOME/.local/share}/keiko-linux-lab/tf-python/.venv/bin/activate"
cd "/path/to/your/TF/application"
./start.sh
```

This works for launchers that use the active Python when the requested
imports are present (for example Atlas, Character Analyzer and Nexus).
Some other launchers deliberately create or install into their own
project-local `.venv`, regardless of activation. Do not replace these
environments with symlinks or modify the launchers silently.

To prepopulate an application's own isolated environment, specify its exact
path. This installs the complete common package set there, so it consumes
additional disk space; pip normally reuses cached downloads. Use this only
for apps whose existing launchers expect an app-local `.venv`:

```bash
cd "/path/to/keiko-linux-lab/Python Essentials"
./install.sh --dry-run --venv "/path/to/TF/application/.venv"
./install.sh --apply --venv "/path/to/TF/application/.venv" --no-browser
./install.sh --check --venv "/path/to/TF/application/.venv" --no-browser
```

For the turn downloader, omit `--no-browser` so its compatible Chromium
is installed too. Preserve application-specific initialization in
`start.sh` (especially database setup in the turn searcher). If you run
an application's entry point directly, follow its own README first.
When an application has stricter or different requirements, use its own
environment and requirements rather than forcing everything into one.

## Options

| Option | Effect |
| :--- | :--- |
| `--dry-run` (default) | Read-only plan: no installation or creation |
| `--apply` | Install missing/incompatible dependencies into a venv, then verify |
| `--system` | With apply, install native packages; with dry-run, show the plan |
| `--check` | Run pip consistency, required version and import checks |
| `--no-browser` | Skip Chromium download/presence check (Playwright Python remains installed) |
| `--upgrade` | Explicitly allow upgrading existing Python dependencies within declared requirements |
| `--python PATH` | Use a selected installed base CPython interpreter |
| `--venv PATH` | Choose an isolated environment, including an app-local `.venv` |

For a normal package refresh:

```bash
./install.sh --apply --upgrade
```

To select an older already-installed interpreter if an Arch Python update
arrives before compatible binary wheels:

```bash
./install.sh --apply --python /usr/bin/python3.12 --venv "$HOME/.local/share/keiko-linux-lab/tf-py312/.venv"
```

The executable path above is an example, not an instruction to install or
downgrade system Python. CPython 3.10–3.15 is accepted; availability of
compatible wheels differs by Python minor version, CPU architecture and
glibc. The installer deliberately uses prebuilt wheels (except pure-Python
odfpy, which only publishes source distributions). If a dependency cannot
be resolved, the installation stops instead of compiling Qt or replacing
your OS Python. CPython 3.12 or 3.13 is a useful alternative when installed
separately. Do not rename or copy a working venv to another machine;
recreate it with the appropriate interpreter instead.

An existing valid, isolated venv can be reused. A stale ABI, non-venv
directory, symlink target or system-site-packages environment is rejected.
No environment is automatically deleted; a failed installation may leave
a partial environment. Rename that directory yourself, or choose another
`--venv` path. Once a Python minor version changes, recreate the environment
rather than trusting a now-incompatible symlink.

## Distribution support

| Family | Native package path | Notes |
| :--- | :--- | :--- |
| Arch / EndeavourOS | `pacman -Syu --needed` | Primary target; official repos only. No AUR. |
| Debian / Ubuntu / Mint | `apt-get update` then `apt-get install` | Resolves time64 package names; Playwright install-deps runs only with system opt-in. |
| Fedora / related RPM systems | `dnf install` | Best-effort native package names; review derivative/release availability. |
| Other glibc Linux | Manual native preparation, then `--apply` | Install Python, venv/ensurepip, Tk, Qt and browser libraries from your distribution. |
| NixOS | Declarative environment (below) | The script refuses automatic venv installation; Nix/evaluation is not tested here. |

Tkinter is supplied by the distribution's CPython/Tk setup, not pip.
Qt wheels include the matching PySide6 Essentials and Addons, including
QtWebEngine; Linux still needs native graphics, input, audio and NSS
libraries. The installer does not install a desktop environment, apply hardware-specific
GPU configuration or disable browser sandboxing. Native graphics libraries
may be installed or updated by the explicitly selected system transaction.

Playwright officially supports particular Debian and Ubuntu releases
and architectures. Its bundled Chromium is a **best-effort** installation
on Arch/EndeavourOS, Fedora and other unsupported distributions. If
Chromium's launch fails due to missing native libraries, inspect the
Playwright error and the distro's packages. Do not disable sandbox
protections as a workaround. System Chromium is not automatically
substituted: the existing Linux downloader explicitly expects the
Playwright-managed browser.

### NixOS

Use a Nix expression based on the package set for your installed NixOS
release. This avoids writing third-party ELF wheels into a conventional
environment whose loader/libraries may not exist on NixOS. For example,
the following is a starting point for a temporary native Python shell:

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [
  tkinter pyside6 pyqtgraph beautifulsoup4 lxml openpyxl pandas
  matplotlib numpy psutil pillow tinycss2 requests plotly playwright
  odfpy certifi truststore
])'
```

Package availability and QtWebEngine integration depend on your nixpkgs
revision; this expression has not been evaluated. Adapt it if a package
is absent, and use matching Nix-packaged Playwright browser binaries.
Run the checker directly in that environment (`python -B check.py`);
run the audited app entry point with the Nix interpreter only after
reviewing its setup steps. Do not let a legacy launcher run sudo/pip
against the immutable Nix store. This repository's
[NixOS profile](../distros/nixos/) remains independent of this setup.

## Verification and limitations

The checker imports the observed third-party modules (including QtWebEngine,
PIL ImageTk and matplotlib Qt backends), checks required versions, standard
library support (Tk, SQLite, SSL, ZIP) and optionally the presence of the
Playwright Chromium executable. It does not open desktop windows, log in
to a website, launch the browser, configure credentials, or test each app
against real data. A successful import does not certify Qt platform
plugins or browser runtime libraries. Try each application's normal
launcher on the target machine.

The package list is derived from actual available source snapshots, with
application-declared constraints where present. It is not a reproducible
hash-locked build. The full installation still needs an online target-machine
test, including graphical programs. Local validation covers syntax and
offline fixtures; it does not install packages or make live TF requests.

### References

- [Python virtual environments](https://docs.python.org/3/library/venv.html)
- [Qt Linux native requirements](https://doc.qt.io/qt-6/linux-requirements.html)
- [Qt for Python package](https://pypi.org/project/PySide6/)
- [Playwright Python system requirements](https://playwright.dev/python/docs/intro)
- [Playwright browser installation](https://playwright.dev/python/docs/browsers)
- [NixOS Python guide](https://wiki.nixos.org/wiki/Python)
- [Repository validation](../docs/validation.md)
