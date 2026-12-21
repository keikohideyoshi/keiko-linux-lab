# Debian

[Keiko Linux Lab](../../README.md) / Debian

An independent i3/X11 profile for Debian, with the original Firefox ESR,
clickable calendar, Conky monitor and keyboard shortcuts retained where
appropriate. The primary target is Debian 13 (Trixie), which packages
i3 4.24, i3blocks 1.4 and Conky 1.22.1. No Arch package manager is required.

> **Status:** configuration reviewed, syntax and mock tests passed. A real
> Debian i3 desktop session and graphical rendering still need testing.

## Components

| Path | Purpose |
| :--- | :--- |
| [.config/i3](.config/i3/) | i3, portable startup, i3blocks 1.4-compatible commands, single-session lock |
| [.config/rofi](.config/rofi/) | Dark purple launcher and confirmed power menu |
| [.config/conky](.config/conky/) | Hungarian system monitor, version-aware startup and APT status |
| [.config/picom](.config/picom/) | Conservative X11 compositor settings |
| [.config/fastfetch](.config/fastfetch/) | System information (2.40+), readable labels |
| [.bashrc](.bashrc) | Optional Bash completion and safe Git-aware prompt |
| [packages.txt](packages.txt) | Reviewed package suggestions, not an installer |
| [weather.sh](weather.sh) | Private-config weather cache updater |
| [calendar-status.py](calendar-status.py) | Optional calendar; no personal schedule in source |

## Installation and verification

1. Start with a working Debian graphical X11 installation. Review the
   [package suggestions](packages.txt), existing audio stack and desktop
   packages. Install only packages you need using Debian APT.
   Fastfetch is available in Debian 13, not necessarily older releases.
   On a laptop, brightness and power profiles are optional.
2. Back up your home configuration. From this profile, selectively copy
   the contents of `.config/` to `~/.config/` and the weather and
   optional calendar scripts (including `calendar-status.py`) to your home
   directory. Keep executable permissions; merge the Bash snippet manually,
   especially if you already use prompt hooks. Nothing rewrites system
   settings, starts a display manager, upgrades Debian or installs software.
3. Before logging into i3, run
   `i3 -C -c ~/.config/i3/config` to check the configuration. The profile uses
   the default home config path; if you use a custom XDG directory, adapt
   the i3 paths accordingly.
4. Copy `i3/config.d/90-local.conf.example` to `90-local.conf` after
   checking outputs with `xrandr --query`; uncomment only matching output
   assignments. Copy `i3/session.env.example` to `session.env` for optional
   owned wallpapers or compositor choices. Both local files are ignored.
5. The original Mod+b opens Firefox ESR, Mod+F1 opens shortcut help,
   Mod+l locks and Mod+Shift+e opens the confirmed power menu. The clock
   opens YAD on left click if installed. Volume helpers use the existing
   PulseAudio-compatible server, including PipeWire-Pulse. Font Awesome
   provides the bar icons.
6. Run `bash ~/.config/conky/start.sh` to test the widget before enabling
   startup. It selects `conky.conf` for versions below 1.23 and
   `conky-modern.conf` for newer versions. The old
   `.config/i3/conky/conky.conf` path remains a compatibility entry point
   for the legacy config. All variants use a single maintained layout
   and do not automatically refresh APT or install anything.
   APT counts reflect existing local package indexes; missing indexes,
   parsing failures and command failures are not reported as zero.
7. For weather use the [local configuration guide](../../docs/weather-configuration.md).
   The separate optional `i3/scripts/openweather` CLI preserves city-ID
   options and `--setup`, `--show-config`, `--force-refresh`.
   It reads simple literal assignments from the shared weather.env and
   its legacy private config (no shell evaluation); environment and CLI
   options override those values. Prefer config/env over passing API keys
   on a command line. It uses Python standard-library HTTPS and a private
   per-location/unit cache; stale output is labeled. Setup requires a
   numeric city ID. Coordinate and city-name users should use weather.sh.
8. Personal schedule widgets are disabled by default; copy the generic
   `.config/keiko-lab/schedule.json.example` template privately if needed.
   The original root-level shell entry points use the generic helper.

## References

- [Debian 13 release information](https://www.debian.org/releases/trixie/)
- [Debian i3blocks manual](https://manpages.debian.org/trixie/i3blocks/i3blocks.1.en.html)
- [Debian Conky package](https://packages.debian.org/trixie/conky-all)
- [Debian Fastfetch package](https://packages.debian.org/trixie/fastfetch)
- [Generic i3 profile](../../dotfiles/i3/)
- [Local wallpaper setup](../../assets/wallpapers/)
