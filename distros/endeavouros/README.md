# EndeavourOS

[Keiko Linux Lab](../../README.md) / EndeavourOS

An independent EndeavourOS i3/X11 profile. It preserves numbered workspaces,
Chromium, the dark purple accents, Hungarian Conky and the original Midnight
Graphite terminal palette, while removing hard-coded monitor, user and
hardware assumptions. The official package list targets Arch-based x86_64
systems, not Debian.

> **Status:** configuration reviewed; syntax and mock tests passed. A real i3
> session, graphical rendering and actual mirror/API queries still need
> testing. The dedicated installer 1.2 now uses this profile directly.

## Components

| Path | Purpose |
| :--- | :--- |
| [i3](i3/) | Window manager, status bar, startup, hardware utilities |
| [Conky](conky/) | Hungarian system monitor, modern and legacy window options |
| [Dunst](dunst/) | Purple-accent notification theme, follows the pointer |
| [GTK](gtk-3.0/) and [Nano](nano/) | Portable dark-style preferences and syntax highlighting |
| [Rofi](rofi/) | Dark launcher, key hints and confirmed power menu |
| [Picom](picom/) | Conservative X11 compositor settings |
| [Fastfetch](fastfetch/) | System information and automatic distro logo |
| [Terminal theme](xfce4%20terminal/dark.conf) | Midnight Graphite, corrected 16-color palette |
| [.bashrc](.bashrc) | Optional Git-aware, exit-status-sensitive Bash prompt |
| [packages.txt](packages.txt) | Official-repository package suggestions |
| [check-profile.sh](check-profile.sh) | Read-only required/optional command checker |
| [weather.sh](weather.sh) | Private-config weather cache updater |
| [calendar-status.py](calendar-status.py) | Optional calendar; no personal schedule in source |

## Using the profile

1. Start with a working EndeavourOS graphical X11 installation. Run
   `bash check-profile.sh` from this directory. The report checks command
   availability, not versions, active services or real graphics. Review
   packages.txt and your current audio stack. Install only packages you need
   using your normal full Arch update workflow. Never run pacman -Sy alone;
   do not install an alternative audio server over an existing working one.
2. Back up your home configuration. The profile uses its original flat repo
   layout: selectively copy i3/, conky/, rofi/, picom/, fastfetch/, dunst/, gtk-3.0/, gtk-4.0/, nano/ and
   keiko-lab/ into `~/.config/`; copy weather.sh and optional calendar
   scripts (including calendar-status.py) into your home directory. Preserve
   executable permissions. Merge the Bash snippet into your own configuration
   rather than overwriting aliases or existing prompt hooks; the prompt and
   Fastfetch icons use a Nerd Font. Do not copy the repository root over your
   home.
3. Before logging into i3, run
   `i3 -C -c ~/.config/i3/config`. The profile targets the default home config
   path. Custom XDG paths require adjusting the corresponding i3/Conky paths.
   Mod+b launches Chromium, Mod+F1 opens shortcut help, Mod+l locks the
   screen, and Mod+Shift+e opens the confirmed power menu. Sleep actions
   require the running xss-lock integration. Left-clicking the clock opens
   an optional YAD calendar. i3blocks uses explicit script paths and refreshes
   volume on a signal after a hotkey change.
4. Copy `i3/config.d/90-local.conf.example` to `90-local.conf` and customize
   monitor names using `xrandr --query`. Copy `i3/session.env.example`
   to `session.env` for explicitly selected wallpapers or compositor choices.
   Neither local file belongs in Git. Default workspace placement and
   wallpaper are not forced. Keep the existing desktop if you only want
   one component.
5. Test Conky with `bash ~/.config/conky/start.sh` before using autostart.
   It selects the current `conky.conf` (1.23+) or `conky-legacy.conf`.
   The old i3/conky/conky.conf is a compatibility entry point for the
   current configuration. Update counts use pacman-contrib's checkupdates
   and its separate temporary package database; the main package database
   and installed packages are not changed. The count excludes AUR, and
   failures or unknown output display N/A rather than zero. An optional
   i3blocks repository updates block is supplied but disabled by default.
6. Install the original terminal theme with the corrected palette syntax:
   copy dark.conf (under xfce4 terminal/) into
   `~/.local/share/xfce4/terminal/colorschemes/midnight-graphite.theme` and
   select Midnight Graphite under Xfce Terminal Preferences > Colors.
7. For Conky weather, follow [the local guide](../../docs/weather-configuration.md).
   The separate optional i3/scripts/openweather CLI supports the previous
   city-ID options and --setup, --show-config and --force-refresh. The
   CLI reads literal assignments (not shell code), uses private atomic
   caching with city and unit validation, and labels stale data.
   Use weather.sh for coordinates or city-name configuration.
8. Calendar wrappers are retained but no personal widgets are enabled.
   Copy keiko-lab/schedule.json.example to the local untracked configuration
   if needed.

## Related resources

- [Generic i3 profile](../../dotfiles/i3/)
- [Keiko EndeavourOS Installer](../../installers/keiko-endeavouros/) — 1.2 uses a reviewed file manifest from this canonical profile.
- [Arch checkupdates manual](https://man.archlinux.org/man/checkupdates.8.en)
- [Arch Conky package](https://archlinux.org/packages/extra/x86_64/conky/)
- [Local wallpaper setup](../../assets/wallpapers/)
