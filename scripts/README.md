# Automation scripts

[Keiko Linux Lab](../README.md) / Automation

Run scripts individually after reviewing their scope. The configuration and
maintenance scripts now preview potentially destructive operations by default.
Exporting package names is a non-destructive file-writing operation. None of
these scripts are called by the repository migration.

## Installation

The six standalone installers are independent tools. Start with a preview;
none of them is executed by migration. For Arch package installation, read
[Arch news](https://archlinux.org/news/) and check mirrors, free space and
backups before applying. Package availability is checked against existing
local Pacman sync databases, which may be stale. Missing packages abort the
plan instead of triggering an AUR build. Applying uses one full
`pacman -Syu --needed` transaction with Pacman's normal confirmation, not
partial upgrades. The preview is not a guarantee of transaction success.

| Script | Current behavior |
| :--- | :--- |
| [install-script.sh](installation/install-script.sh) | Select base, desktop and/or application package profiles. |
| [aur-package-installer.sh](installation/aur-package-installer.sh) | Fetch into a new checkout; separately review and build as a regular user. |
| [flatpak-script.sh](installation/flatpak-script.sh) | User or system scope, explicit Flathub opt-in and selectable app IDs. |
| [clamav.sh](installation/clamav.sh) | Preview or scan explicit paths; distinguish detections and errors. Optional Arch installation. |
| [nvidia-script.sh](installation/nvidia-script.sh) | Require compatible GPU and explicit driver/kernel combination, optional 32-bit libraries. |
| [radeon-script.sh](installation/radeon-script.sh) | AMD GPU gate and explicit compatibility confirmation, optional 32-bit libraries. |

### General packages

The editable manifests in [installation/packages](installation/packages/)
replace the old monolithic package list. The default profile installs only
general utilities. Desktop is an optional X11/i3 package group, not a full
session or distribution installation; applications is a separate choice.
Fastfetch replaces Neofetch. Hardware-specific drivers, networking and audio
stack decisions, login manager activation, gaming, video editing,
virtualization, DKMS modules and other specialized tools are deliberately
not installed by default. Some former AUR choices remain in
[aur-optional.txt](installation/packages/aur-optional.txt) as review
candidates, not an executable installation list.

```bash
bash scripts/installation/install-script.sh
bash scripts/installation/install-script.sh --profile base --profile desktop --profile applications
# After review:
# sudo bash scripts/installation/install-script.sh --profile base --profile desktop --apply
```

### Graphics drivers

The display-class PCI vendor check is deliberately conservative; it does not
identify a compatible driver branch automatically. Confirm your GPU's exact
model, kernel, display setup, firmware, Secure Boot and NVIDIA's current
[supported products](https://www.nvidia.com/en-us/drivers/) before selecting
an appropriate driver. Arch's [590 transition notice](https://archlinux.org/news/nvidia-590-driver-drops-pascal-support-main-packages-switch-to-open-kernel-modules/)
explains why the previous unconditional NVIDIA install is unsuitable for
older hardware. NVIDIA's current open module packages are
[nvidia-open](https://archlinux.org/packages/extra/x86_64/nvidia-open/),
[nvidia-open-lts](https://archlinux.org/packages/extra/x86_64/nvidia-open-lts/)
and [nvidia-open-dkms](https://archlinux.org/packages/extra/x86_64/nvidia-open-dkms/).
Multiple or custom kernels require explicit DKMS selection; matching headers
must exist. Legacy NVIDIA branches need a separate manual review, not
automatic replacement. On AMD, confirm amdgpu/RADV support; some older cards
need additional configuration or a different driver.

```bash
bash scripts/installation/nvidia-script.sh
bash scripts/installation/nvidia-script.sh --driver nvidia-open
# ONLY for a verified compatible card and standard linux kernel:
# sudo bash scripts/installation/nvidia-script.sh --driver nvidia-open --confirm-compatible --apply

bash scripts/installation/radeon-script.sh
# sudo bash scripts/installation/radeon-script.sh --confirm-compatible --apply
```

Optional `--32bit` requests 32-bit graphics libraries; multilib must already
be configured. No repository enablement, bootloader changes, kernel
parameters, module reload, initramfs editing or forced reboot are performed
by these scripts. Review package-manager conflicts and normal hooks; a
successful package transaction does not prove a working graphical session.

### AUR, Flatpak and ClamAV

```bash
bash scripts/installation/aur-package-installer.sh --fetch PACKAGE --directory "$HOME"
# Repeat with --apply to clone. Inspect the printed checkout and every source.
# After a full Arch upgrade and base-devel installation:
# bash scripts/installation/aur-package-installer.sh --build /path/to/checkout --reviewed --apply
# Add --install only if you also want makepkg to install the result.

bash scripts/installation/flatpak-script.sh --user --app com.github.tchx84.Flatseal --add-flathub
# Repeat with --apply to actually add the official remote (if missing) and install.
# Omit --app to select the original four applications.

bash scripts/installation/clamav.sh --install
# sudo bash scripts/installation/clamav.sh --install --apply
bash scripts/installation/clamav.sh --path "$HOME/Downloads"
# Repeat with --scan to actually scan the directory.
```

- AUR fetch requires a pre-existing parent directory outside this repository.
  The unique checkout is preserved, including on failure. Build mode
  requires a checkout from the AUR HTTPS origin and explicit review;
  this does not authenticate or sandbox its code. Inspect all files,
  including PKGBUILD, install scripts, patches and upstream sources.
  Do not build as root. Complete a normal system upgrade first; makepkg
  may still prompt to install dependencies. See
  [AUR guidance](https://wiki.archlinux.org/title/Arch_User_Repository) and
  [makepkg](https://man.archlinux.org/man/makepkg.8.en).
- Flatpak defaults to the current desktop user; use --system explicitly for
  system-wide installation. Existing remotes with an unexpected URL are
  refused, not overwritten. Check application provenance and permissions.
  See [Flatpak instructions](https://docs.flatpak.org/en/latest/using-flatpak.html).
- ClamAV needs current virus definitions; update them using the distribution's
  freshclam service or documented manual process (not both simultaneously).
  The script never starts services, deletes files, quarantines or moves
  detections. Exit 0 means no detections were reported, 1 means detections,
  2 means errors. A clean result is not proof every file is safe or readable.
  ClamAV's own exclusions, format support and scan limits still apply.
  See [clamscan](https://man.archlinux.org/man/clamscan.1.en).

> **Testing:** shell syntax and simulated package, hardware, AUR, Flatpak
> and scanner commands. No real privileged package transaction, GPU
> installation, downloaded AUR build or virus scan was performed.

## Maintenance and backup

| Script | Current behavior |
| :--- | :--- |
| [backup.sh](maintenance/backup.sh) | Explicit destination, file-level archive, private file permissions, integrity/listing checks; no overwrite. |
| [cleaner.sh](maintenance/cleaner.sh) | Conservative Pacman cache preview/removal, optional journal vacuum, orphan list only. |
| [export-packages.sh](maintenance/export-packages.sh) | Exports explicit all/native/foreign names to a unique private directory. |
| [import-packages.sh](maintenance/import-packages.sh) | Preview local repo availability; apply with full upgrade and normal confirmation. |
| [regenerate-grub.sh](maintenance/regenerate-grub.sh) | Generate and syntax-check a candidate, preserve a backup, replace only an existing configured grub.cfg. Does not install a bootloader. |

### Examples

Run from the repository root. Start with the unprivileged preview.

```bash
bash scripts/maintenance/backup.sh --destination /path/to/existing-backup-dir
bash scripts/maintenance/backup.sh --destination /path/to/existing-backup-dir --source "$HOME/Documents" --apply

bash scripts/maintenance/cleaner.sh
sudo bash scripts/maintenance/cleaner.sh --keep 3 --apply
# Optional journal retention: review logs before rotating archived entries.
# sudo bash scripts/maintenance/cleaner.sh --journal-size 500M --apply

bash scripts/maintenance/export-packages.sh --output .
bash scripts/maintenance/import-packages.sh ./packages-EXAMPLE/official.txt
# After checking the list, mirror status, Arch news and available disk space:
# sudo bash scripts/maintenance/import-packages.sh ./packages-EXAMPLE/official.txt --apply
```

- Backup defaults are /etc, /home and /var. Use an existing destination
  **outside every selected source**. This may contain credentials, personal
  documents and private databases. Use trusted storage, preferably encrypted;
  the archive is not itself encrypted. The destination must support private
  file permissions and hard links (e.g. ext4); FAT/exFAT is not supported.
  Nested mount points are excluded, so specify separate mounted sources
  explicitly. Common cache patterns are excluded and repeatable --exclude
  options use GNU tar patterns relative to /. This is a file-level archive,
  not a disk image or consistent live database backup. Stop or snapshot
  relevant services and verify a restore to a separate directory. If files
  cannot be read or change during backup, tar may fail and no final archive
  is published. Only run as root if the selected files require it.
- Cleaner requires pacman-contrib. It keeps at least three cached versions,
  never wipes /tmp, never removes orphans automatically and does not use
  pacman -Scc. Journal vacuuming is a separate explicit choice and deletes
  archived log entries; no live journal size guarantee is implied.
- Native/foreign classification reflects the current Pacman databases;
  foreign may include locally built packages other than AUR. The export
  is a name list, not a package-version lockfile or complete backup. Generated
  inventory directories and backup archive names are ignored in this repository. The
  importer uses the local sync catalogs only during preview, rejects unsafe
  names, deduplicates entries and never executes an AUR build. In apply mode
  it refuses unavailable targets unless --skip-unavailable is explicitly
  selected. It invokes a full pacman -Syu --needed transaction, not a partial
  upgrade; the catalogs can change between preview and the transaction.
  Read Pacman's output and resolve any upgrade failure before further
  package operations.

## Configuration changes

| Script | Current behavior |
| :--- | :--- |
| [lightdm-autologin.sh](configuration/lightdm-autologin.sh) | Manage a separate LightDM drop-in for an explicitly selected normal user. |
| [swappiness-script.sh](configuration/swappiness-script.sh) | Manage a separate sysctl drop-in with a validated value; optional targeted live change. |
| [make-grub-ryzen.sh](configuration/make-grub-ryzen.sh) | Read-only GRUB and running kernel review. Automatic whole-file hardware tuning has been retired. |

```bash
bash scripts/configuration/lightdm-autologin.sh --enable your-user
# sudo bash scripts/configuration/lightdm-autologin.sh --enable your-user --apply
# sudo bash scripts/configuration/lightdm-autologin.sh --disable --apply

bash scripts/configuration/swappiness-script.sh --value 10
# sudo bash scripts/configuration/swappiness-script.sh --value 10 --apply
# Add --now only if the running value should change immediately.
# sudo bash scripts/configuration/swappiness-script.sh --remove --apply

bash scripts/configuration/make-grub-ryzen.sh
bash scripts/maintenance/regenerate-grub.sh
# Only after checking your actual bootloader and mounted boot filesystem:
# sudo bash scripts/maintenance/regenerate-grub.sh --apply
```

- Autologin allows physical access without entering a password. Do not
  enable it on shared or untrusted machines. It does not create users,
  grant group membership, modify PAM or restart the display manager.
  Arch installations may require membership of the autologin group;
  review the local PAM policy manually. Check the effective LightDM
  settings with lightdm --show-config: main or seat-specific settings can
  take precedence. Disabling removes only the managed file, not other
  autologin settings or existing group memberships.
- Swappiness values 0–200 are supported by modern Linux. There is no
  universally optimal value: storage and swap technology matter. The script
  does not append duplicate entries or reapply all sysctl settings. Removing
  the managed file does not reset the running value. On older kernels some
  values may not be supported. Other files may override the drop-in.
- Both drop-in editors refuse to overwrite unrelated files or symlinks,
  make separate backups and do not restart services. The helper
  [safe-config.sh](lib/safe-config.sh) is sourced by the editors, not an
  executable command for system changes.
- The old Ryzen-specific GRUB script is now a read-only review because the
  previous complete replacement included potentially incompatible kernel
  parameters, monitor/theme choices and disabled recovery visibility.
  Manually change only the needed setting in your backed-up configuration.
  The separate regeneration tool requires the existing regular grub.cfg
  (default /boot/grub/grub.cfg, or a canonical --output path), GRUB tools
  and a verified mounted boot filesystem. It generates a temporary file,
  checks syntax and boot menu entries, and backs up the old file before
  publishing it. It does **not** reinstall GRUB, call grub-install, change
  EFI settings or reboot. Syntax-check success is not a boot guarantee.

> **Testing:** shell syntax, real temporary-directory archive/restore tests,
> configuration-file helper tests and simulated package, GRUB and service
> commands. No privileged operations on a live installation were tested.

## References

- [Pacman](https://man.archlinux.org/man/pacman.8.en)
- [paccache](https://man.archlinux.org/man/paccache.8.en)
- [GRUB syntax checker](https://man.archlinux.org/man/grub-script-check.1.en)
- [Linux VM sysctl documentation](https://docs.kernel.org/admin-guide/sysctl/vm.html)
