# Endeavour Care 2.0.1 — Obsidian

[Keiko Linux Lab](../../README.md) / Applications

Graphical maintenance and diagnostics for Arch Linux and EndeavourOS.
Version 2.0.1 preserves the 2.0 interface, history, diagnostics and manual
cleanup confirmation while making cache selection and safety checks more
conservative.

## Install and start

Use the distribution's matching Python and PySide6 packages. A functional
graphical Polkit authentication agent is needed for system cleanup.

```bash
bash start.sh --check
# After reviewing Arch news, mirrors, free space and backups:
# bash start.sh --install
bash start.sh
```

The optional --install does a normal full Pacman transaction for the
required packages, including python, pyside6, pacman-contrib, polkit and
system utilities. The app uses /usr/bin/python and does not install
anything using pip. Do not start it as root. No package is automatically
installed just by launching.

## Features and scope

- System cleanup: keep the latest three cached package versions; removing
  **all** archived versions of uninstalled packages is now a separate
  manually selected row for Pacman and for yay. Both estimates can
  overlap. Only the standard /var/cache/pacman/pkg is targeted for Pacman,
  and discovered user-owned yay cache directories for yay. A detected
  Pacman database lock or mounted/symlinked target blocks cleanup.
  Never run package updates concurrently.
- Archived journal pruning (14 days), older core dumps (14 days) and
  systemd-tmpfiles cleanup according to the host's configured rules.
- Individually selected native browser and application cache folders.
  Browser processes must be closed; Flatpak/Snap profiles are not scanned.
  Symlinks and mount points, including bind mounts, are refused. User-only
  cache targets must be within the user's home cache. User caches can
  include offline data; selection is not a guarantee of harmless deletion.
- Diagnostics: package database and file integrity, orphan list, failed
  system/user units, SSD TRIM status and configuration remnants. No
  automatic orphan removal or service repair.
- History: ~/.local/state/endeavour-care/history.jsonl (or XDG_STATE_HOME).
  Existing history is preserved, and new records are private (mode 600).
  A malformed or unsafe history destination prevents cleanup.

Every deletion still requires manual selection and confirmation. Close
affected applications and arrange a trusted backup. Estimates are
approximate and can overlap; failed/unrecognized estimates display
Ismeretlen. The disk delta is for the root filesystem, not all mounts.
Raw diagnostic output may be in English. A partial failure does not undo
earlier actions.

> Testing: Bash/Python syntax and temporary cache, history and simulated
> command tests. No real privileged cleanup, Polkit dialog, package
> installation or live Qt session has been tested.

- [paccache](https://man.archlinux.org/man/paccache.8.en)
- [findmnt](https://man.archlinux.org/man/findmnt.8.en)
- [Arch PySide6 package](https://archlinux.org/packages/extra/x86_64/pyside6/)
