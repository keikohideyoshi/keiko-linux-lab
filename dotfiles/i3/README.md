# i3 window manager

[Keiko Linux Lab](../../README.md) / i3 window manager

The main X11 tiling-desktop profile, including i3blocks, desktop utilities and other legacy configurations.

> **Status:** main configuration, startup, locking, Rofi and hardware-aware status scripts and Conky modernized. Syntax/runtime verification on an actual X11 session is still pending.

## Included files

| Path | Purpose |
| :--- | :--- |
| [i3 configuration](.config/i3/config) | Window manager settings, autostart and shortcuts |
| [i3blocks](.config/i3/i3blocks.conf) | Status bar configuration |
| [Keybindings](.config/i3/keybindings) | Shortcut reference |
| [Status scripts](.config/i3/scripts/) | Battery, audio, CPU, memory, temperature, weather and other status helpers |
| [Conky](.config/conky/conky.conf) | Desktop information display |
| [Fastfetch](.config/fastfetch/config.jsonc) | System information appearance |
| [Rofi](.config/rofi/config.rasi) | Launcher configuration |
| [Picom](.config/picom/picom.conf) | Compositor configuration |
| [Polybar](.config/polybar/config.ini) | Optional alternative status bar |
| [Additional settings](.config/) | Thunar, terminal and editor settings, plus local utility scripts |

## Before using this profile

- Monitor assignments and wallpapers are optional local settings rather than fixed connector names or personal paths.
- Compare the keybindings and autostart commands to your installed programs before using the profile.
- Review the .config directory selectively; do not overwrite your entire home configuration.
- Weather caches use a local API key. Follow the weather setup guide rather than inserting a key into a script.

## Related resources

- [Weather configuration](../../docs/weather-configuration.md)
- [Legacy weather plugin](.config/i3/weather-plugin.sh): reads the local weather cache, flags stale values and accepts an explicit `--refresh` argument. No automatic location lookup.
- [EndeavourOS profile](../../distros/endeavouros/)
- [Debian profile](../../distros/debian/)
- [Local wallpaper setup](../../assets/wallpapers/)

## Modernized core

- [i3 config](.config/i3/config) retains the original shortcuts, gaps and purple
  accent without forced monitor routing.
- [Local monitor example](.config/i3/config.d/90-local.conf.example) can be
  copied to `90-local.conf` after adapting connector names.
- [Session settings](.config/i3/session.env.example) can be copied to
  `~/.config/i3/session.env` for local wallpaper paths and compositor selection.
  The default prefers Picom and falls back to xcompmgr.
- [Rofi theme](.config/rofi/themes/keiko-dark.rasi) is standalone, with no pywal dependency.
- Main startup commands skip missing optional applications. The manual
  locker uses private temporary files; before-suspend locking uses
  i3lock with xss-lock's recommended sleep-lock transfer.
- Personal calendar widgets are not enabled in the generic Conky profile.
  The generic widgets now read an optional untracked local calendar instead of including personal schedule data.

## Validate before installing

From the repository root, on a machine with i3 and Rofi already installed:

```bash
i3 -C -c dotfiles/i3/.config/i3/config
rofi -rasi-validate dotfiles/i3/.config/rofi/themes/keiko-dark.rasi
```

These checks do not install the configuration. Back up your existing i3
configuration before making any changes to your active session.

This profile uses i3 4.20 or newer for optional include files. Components
referenced by the configuration include i3blocks, Rofi, xss-lock, i3lock,
dunst, dex, XRandR, xset, Picom or xcompmgr, Conky, feh, pactl, brightnessctl,
playerctl, lm_sensors, sysstat and the configured applications. The list
describes commands and components, not a confirmed package installation plan.
Flameshot, scrot, ImageMagick, pavucontrol and notification support are optional
depending on which features you use.

Install or copy only selected files to your own configuration directory.
The active scripts used by the modernized core have executable modes.
The optional Polybar, Picom and several legacy utilities are modernized. Full desktop validation and imported application-specific settings still need review.

## Hardware and Conky

- Python 3 and iproute2 power the shared read-only [hardware helper](.config/i3/scripts/hardware_status.py).
- CPU and GPU temperatures use Linux hwmon sensor names and labels, with
  an optional NVIDIA utility fallback. Unsupported readings report `N/A`.
  To choose a particular hwmon driver, pass `--chip coretemp` (example).
- Bandwidth automatically resamples the current IPv4 or IPv6 default-route
  interface; an explicit interface can be selected with `IFACE` or `-i`.
  The former arbitrary AWK format command is no longer supported.
- Optional laptop battery, NetworkManager VPN and power profile blocks are
  commented out in i3blocks. Battery readings exclude device-scope batteries;
  this is not a Bluetooth peripheral battery tool.
- The Conky startup selector chooses the legacy window options below 1.23
  and the current color/alpha options at 1.23+. Copy both variants and start.sh.
- Conky preserves Hungarian labels, uses threaded external commands, and
  no longer requires a specific Ethernet adapter or CPU/GPU model.
- Arch package status uses pacman-contrib's checkupdates without changing
  the system package database. Failed/unavailable checks return `N/A`.
- Old weather caches may not contain the unit; new caches record it. A cache
  older than two hours is marked as old. Optional playerctl handles media.

Copy the hardware helper together with its companion scripts. The Conky
configuration expects the profile in the standard `~/.config` location.
Hardware reads and failure paths were tested with fixtures; actual sensor
availability varies by hardware and kernel. Conky and i3 still need a real
desktop test.

## Optional desktop components

- **Polybar 3.7+**: the dark alternative bar has a fixed readable palette,
  multi-monitor layout and a single tray on the primary output (or first
  detected output). The standard i3bar remains the default. Disable its bar
  block in your private i3 configuration before starting Polybar manually.
  Run `bash ~/.config/polybar/launch.sh` in a terminal; Ctrl+C ends that
  foreground launcher. Run with `--restart` only when intentionally replacing
  existing IPC-enabled Polybar instances. Monitor additions/removals can
  require restarting the launcher.
- **Picom**: conservative XRender configuration, vsync, opaque windows and
  no expensive effects. Test GLX locally if preferred.
- **Fastfetch**: detects the actual distribution; removed public-IP lookup
  and network details. Bash startup no longer runs it automatically unless
  `KEIKO_SHOW_FASTFETCH=1` is set. Merge the optional Bash snippet.
- **Audio**: optional cycling script uses pactl on PulseAudio/PipeWire-Pulse,
  preserves explicitly routed streams and handles multi-digit IDs.
- The legacy mount command now requires an explicit fstab mountpoint and
  does not invoke sudo. The old shutdown launcher opens the confirmed power
  menu. Keyboard brightness requires a kernel LED backlight; it is not a
  proprietary keyboard configuration or battery utility.

## Optional private calendar

Copy `.config/keiko-lab/schedule.json.example` to
`~/.config/keiko-lab/schedule.json` and customize an actual A-week Monday and
weekday entries (1 Monday through 7 Sunday). Never commit the private file.
The generic scripts are still opt-in; weekday prediction skips weekends,
not public or school holidays. The previous calendar content is not in this
profile's current files. Older versions, other profiles and archives still
require privacy review before publishing.

### References

- [Polybar configuration](https://github.com/polybar/polybar/wiki/Configuration)
- [Picom manual](https://picom.app/picom.1.html)
- [Fastfetch logo options](https://github.com/fastfetch-cli/fastfetch/wiki/Logo-options)
- [Linux hwmon interface](https://docs.kernel.org/hwmon/sysfs-interface.html)
- [Conky variables](https://conky.cc/variables)
- [checkupdates manual](https://man.archlinux.org/man/extra/pacman-contrib/checkupdates.8.en)
- [i3 User's Guide](https://i3wm.org/docs/userguide.html)
- [i3blocks manual](https://vivien.github.io/i3blocks/)
- [i3lock manual](https://man.archlinux.org/man/extra/i3lock/i3lock.1.en)
- [Rofi theme manual](https://man.archlinux.org/man/rofi-theme.5)
