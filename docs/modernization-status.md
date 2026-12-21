# Modernization and testing status

[Keiko Linux Lab](../README.md) / Documentation

This page records what has actually been checked. The major profiles, scripts and applications have been reviewed incrementally.
Target-system installation and live desktop operation remain separate tests.

| Area | State |
| :--- | :--- |
| Repository inventory and file organization | Verified against the original snapshot |
| Legacy wallpapers | 18 distinct images preserved in the private archive; excluded from the public tree pending redistribution permission |
| Legacy weather cache scripts | Bash syntax checked; mock success and failure tested |
| Real OpenWeather requests | Not yet tested with a newly configured key |
| i3 generic profile | Main config, startup, screen locking, launcher, hardware-aware status scripts, version-aware Conky, Picom, alternate Polybar and several legacy utilities reviewed; generic calendar replaced personal data; X11 runtime test pending |
| bspwm | Startup, native Polybar, hotkeys, hardware helpers and local overrides modernized; mock tests passed; X11 runtime pending |
| Hyprland | Lua configuration for 0.55+, legacy 0.54, native Waybar, lock, screenshot, hardware scripts and local settings reviewed; mock tests passed; Wayland session test pending |
| XFCE | Modern/legacy Conky selector, portable hardware and update checks, Fastfetch, local calendar; mock tests passed; X11 rendering pending |
| Debian | Debian 13 i3/i3blocks 1.4, Firefox ESR, safe session and calendar, APT cache status, Conky version selector and weather CLI; syntax/mock tests passed; X11 runtime pending |
| EndeavourOS | Portable i3/i3blocks, local monitor and session configuration, Arch repo-only checkupdates, Conky version selector, weather CLI, Midnight Graphite palette and dependency checker; syntax/mock tests passed; X11 runtime pending |
| NixOS | Consolidated original configuration3.nix into one profile; private hardware/identity, preserved stateVersion guidance, current module/package review, optional VirtualBox/GC; actual Nix parse, evaluation and build pending |
| System maintenance and configuration scripts | Safe previews, conservative cache cleanup, native/foreign package export/import, tested file-level backup, isolated drop-ins and guarded GRUB regeneration; syntax and fixture tests passed; live privileged operations pending |
| Standalone installation scripts | Preview-first, grouped native packages, explicit GPU compatibility, separate AUR fetch/build, scoped Flatpak and truthful ClamAV results; shell syntax and fixture tests passed; live installation pending |
| Echo VLC and Endeavour Care | Exact latest supplied Echo 0.3.3 source reconciled, explicit venv/native setup, launcher validation, protected in-app update; Endeavour Care 2.0.1 conservative split cache actions, lock/mount checks, secure history; 37 fixture checks passed; live GUI, network, privileged operations pending |
| EndeavourOS installer | Unified source 1.2; canonical profile, curated baseline, reviewed historical list, private versioned inventory and explicit restore; former payload and unsafe legacy ZIP snapshots removed from current tree; syntax and fixture tests passed; live installation/timer pending |
| Repository validation | Static checker, GitHub Actions workflow, executable-bit and tracked-ignored-file guards; Bash/sh, Python, JSON(C), XML, Markdown, Lua and YAML checked locally; Nix parser unavailable locally; Perl compile checks intentionally excluded; hosted CI run pending |
| Final current-tree hygiene and documentation | Repository landing page, contribution and security guides, publication checklist; residual recent-file paths and bookmark removed; legacy weather cache adapter made location-independent; uncertain third-party wallpapers excluded from the public snapshot |
| Python Essentials | Source dependency audit across 12 Linux application snapshots and one Windows supplementary downloader snapshot; isolated venv setup, native package plans, version/import checks and browser setup; offline fixture tests; real internet installation, native graphics and browser tests pending |
| Historical archives and release publishing | Superseded ZIPs retained in the separate private archive; public repository starts from a clean source snapshot; clean release preparation pending |

The public source snapshot excludes the legacy Git history, local credentials,
private profile data and uncertain wallpapers. Earlier copies are handled
separately. Any previously exposed credential must be revoked or rotated.

## Remaining work

1. Perform live target-system checks, including dependency installation with
   [Python Essentials](../Python%20Essentials/), before describing profiles
   or releases as fully tested.
2. Verify new artwork permissions and keep private data out of future commits
   using the [publishing checklist](publishing.md).
3. Run hosted CI and prepare clean release archives after publication approval.

Never interpret a successful syntax check as proof of a functioning desktop or
safe system operation.
