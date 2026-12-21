# Keiko EndeavourOS Installer 1.2

[Keiko Linux Lab](../../README.md) / Installer

Preview-first **post-installation** setup for EndeavourOS/Arch Linux + i3/X11.
It is not a disk installer, a full system image, or a backup of personal files.
Run it as your normal desktop user; only explicitly selected Pacman and
system service operations use sudo. Python 3.10+ and Bash are required.

Version 1.2 combines the original 1.1 inventory feature with the reviewed
[EndeavourOS profile](../../distros/endeavouros/). There is no second copy
of the desktop source tree, no automatically selected wallpaper, and no
personal timetable, old home paths or bundled credentials.

## Quick start

From the repository root, on an already installed system:

```bash
cd installers/keiko-endeavouros
./install.sh full --dry-run
# After checking package availability and the desktop changes:
./install.sh full --replace --dry-run
# Only after review:
# ./install.sh full --replace --apply
```

| Mode | Scope |
| :--- | :--- |
| full | Native packages + selected desktop files, optional individually selected service units |
| desktop | Desktop files only; no Pacman or sudo |
| apps | Native packages only |

Preview is the default even when --dry-run is omitted. No directories,
log files, package databases or services are modified by preview. On apply,
different existing files require either --replace (backup all affected
files first) or --keep-existing (explicitly accept a mixed profile).
Existing identical files are skipped. Existing weather.env is always kept.
Symlink destinations and symlink ancestor directories are refused rather
than followed, as are non-regular file collisions. Review local overrides.

The desktop files are selected by [desktop-files.txt](config/desktop-files.txt).
The palette, i3, i3blocks, Rofi, Dunst, Conky, Picom, Fastfetch, GTK settings,
Nano, weather and opt-in calendar helpers come from the canonical profile.
Existing .bashrc is not overwritten; a mergeable snippet is installed as
~/.config/keiko-lab/bashrc.example. The Midnight Graphite terminal palette
is installed under ~/.local/share/xfce4/terminal/colorschemes/.
The profile assumes default ~/.config paths. Local monitor/session overrides,
schedule.json and credential files are never imported from the repo.
Select your own wallpapers in i3/session.env; see the
[local wallpaper setup](../../assets/wallpapers/). Legacy installer images
are retained only in the private archive, not in public source.

Before switching to the new i3 session:

```bash
i3 -C -c ~/.config/i3/config
bash ~/.config/conky/start.sh
```

Graphical runtime and boot behavior require testing on the target machine.
Weather must be configured locally; see [weather configuration](../../docs/weather-configuration.md).
The calendar uses an optional local schedule rather than embedded personal data.

## Packages and services

The default [repo-explicit.txt](packages/repo-explicit.txt) is a curated
hardware-independent baseline: the modern i3 profile plus basic utilities
and commonly used applications. The original 231-name 1.1 list remains
available as [legacy-1.1-repo.txt](packages/legacy-1.1-repo.txt) for manual
review, not automatic installation. Its full dependency inventory is
retained in the separate private archive, not a current install manifest.

Local Pacman catalogs are used for planning. Missing names stop the plan;
--skip-missing explicitly permits skipping them. Catalogs may be stale;
review [Arch news](https://archlinux.org/news/), mirrors, storage and backups.
Apply performs one ordinary `sudo pacman -Syu --needed` transaction, with
normal confirmation; no partial upgrades, forced confirmation or repeated
fallback batches. Hardware drivers, alternative audio or network stacks,
multilib, display-manager selection, custom kernel and VPN setup need
separate review. Use the [standalone installers](../../scripts/README.md)
as appropriate.

The [foreign package list](packages/aur-optional.txt) is informational;
foreign packages are not necessarily AUR. The installer does not install
yay, build AUR packages or silently fetch external code. Use the separate
[review-first AUR helper](../../scripts/installation/aur-package-installer.sh)
for packages you actually need.

The system and user service lists are **review candidates**. Even in full
mode no unit is enabled unless explicitly selected:

```bash
./install.sh full --replace --enable-system fstrim.timer --dry-run
# After verifying that the unit and target hardware are appropriate:
# ./install.sh full --replace --enable-system fstrim.timer --apply
```

Use repeated --enable-system UNIT / --enable-user UNIT options. Only names
in the selected inventory are accepted; uninstantiated templates and the
inventory timer itself are refused. No --now, service restarts, forced
display-manager replacement, autologin, reboot or bootloader changes.
Systemd checks unit availability when enabling. Read all error output;
earlier successful steps are not rolled back if a later operation fails.

## Private automatic inventory (retained from 1.1)

Run on your **existing** system, before reinstalling:

```bash
./backup.sh
./backup.sh --enable-auto
./backup.sh --status
journalctl --user -u keiko-inventory.service
./backup.sh --disable-auto
```

The first command captures the names of installed packages, explicit native
and foreign packages, and enabled system/user units. It is not a file backup
and captures no versions, secrets, dotfiles or app data. A successful
snapshot is published only after all queries finish, and a CURRENT pointer
switches atomically; an unchanged snapshot is not duplicated. It checks
Pacman's lock and package-name stability; do not capture while upgrading.
Recognized enabled unit names are recorded; uncommon escaped unit names
may need manual review. If the user service manager is unavailable, the
capture fails rather than publishing an incomplete snapshot.

Snapshots live outside Git under
~/.local/state/keiko-installer/inventory/ (or XDG_STATE_HOME).
--output /path/to/private-inventory selects a separate directory.
Directories must be owned by your account and private (700); inspect any
existing directory before correcting its permissions. A daily user timer
with Persistent=true and a short randomized delay is optional and requires
a functioning systemd user manager. It does not enable lingering.
The repo must remain at a stable path while the timer is enabled.

If a 1.1 timer is already installed, disable it first with
`systemctl --user disable --now keiko-inventory.timer`, back up its existing
keiko-inventory.service and keiko-inventory.timer files outside the
systemd user unit directory, then run the new --enable-auto. The new
installer refuses to overwrite different pre-existing units. Follow the
same procedure if moving the checkout. The old 1.1 inventory can still be
read explicitly.

Back up the **inventory directory and your own files separately** to trusted
external storage before reinstalling. The inventory may reveal software and
service choices; keep it private. After reinstalling, restore the exported
directory and select it explicitly:

```bash
./install.sh apps --inventory /path/to/saved/inventory --dry-run
./install.sh full --inventory /path/to/saved/inventory --replace --dry-run
# Only after reviewing hardware, packages and files, repeat with --apply.
```

An explicit directory can hold either the 1.1/1.2 CURRENT pointer and
snapshots/ structure or the individual list files. A captured inventory
reflects its original machine: review hardware packages, service units,
changed package names, conflicts and current repositories before applying.
The installer never silently switches to the newest captured inventory;
the default remains the curated baseline.

## Run records and recovery

- Backups of replaced files are under the private state directory's backups/.
  The relative destination tree is preserved. Restore selectively, after
  checking the backup against the current files.
- Apply writes a private runs/receipt.txt in a unique run directory,
  recording the plan and completion/interruption. Pacman retains its detailed
  transaction history in /var/log/pacman.log. Preview writes nothing.
- File copies are atomic individually, not a global transactional rollback.
  A partial failure may leave earlier successful file/package changes in
  place. Do not edit the same home configuration concurrently.
- This tool does not back up or restore TF projects, passwords, home data,
  hardware configuration or personal calendars. Use a separate data backup.

> **Testing:** Python/Bash syntax, temporary-home file copy and backup
> fixtures, private snapshot/pointer and simulated Pacman/systemd tests.
> Live privileged installs, enabled services, actual timers and i3 sessions
> still need target-system testing.
