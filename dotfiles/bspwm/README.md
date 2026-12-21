# bspwm

[Keiko Linux Lab](../../README.md) / bspwm

An independent keyboard-driven X11 desktop using bspwm, sxhkd and Polybar
with the same dark purple palette as the i3 profile.

> **Status:** configuration modernized; shell/Python syntax and mock tests
> passed. A real bspwm X11 session has not yet been tested.

## Components

| Path | Purpose |
| :--- | :--- |
| [bspwmrc](bspwm/bspwmrc) | Tiling layout, unique numbered desktops, colors and initial startup |
| [sxhkdrc](sxhkd/sxhkdrc) | Keyboard shortcuts (focus, move, float, launch and media) |
| [Polybar](polybar/config.ini) | Native bspwm workspaces, primary monitor tray and hardware modules |
| [Picom](picom/picom.conf) | Conservative XRender compositing |
| [Rofi](rofi/config.rasi) | Dark launcher |
| [Hardware helper](bspwm/hardware_status.py) | Linux CPU/GPU, frequency and network readings |
| [Session settings](bspwm/session.env.example) | Optional keyboard layout, wallpaper and startup settings |
| [Local settings](bspwm/local.conf.example) | Optional trusted shell overrides |
| [Packages](packages-arch.txt) | Suggested Arch/EndeavourOS dependencies |
| [Historical packages](installed_packages_2023-12-12.txt) | Original 2023 inventory; not an installation manifest |

## Use in a separate test session

- Back up existing directories under your own `~/.config` first. The five
  sibling folders `bspwm`, `sxhkd`, `polybar`, `picom`, and `rofi`
  are intended to be copied selectively into `~/.config`. Do not overwrite
  the active i3 profile's shared application configurations.
- Start bspwm from a separate X11 session (e.g. a VM). No system package
  installation or display-manager change is performed by this repository.
- The fresh session distributes ten named desktops across detected monitors;
  a restart preserves current desktop assignments. Monitor hotplug may need
  local handling. More than ten monitors receive at least one desktop each.
- Polybar 3.7+ uses one tray on the primary output, or first detected output.
  Secondary bars are compact. Optional frequency, fan, network speed,
  keyboard layout and uptime modules can be added to `modules-right`.
- The original Hungarian keyboard setting is available as
  `KEIKO_KEYBOARD_LAYOUT=hu` in a private `session.env`. Default: leave
  the current layout unchanged. Existing Nitrogen wallpaper settings are
  restored if available; optionally set local wallpaper paths.
- Scripts do not run sudo automatically. The mount utility accepts only a
  single explicit fstab mountpoint. Super+M now opens Thunar instead.
- Power-off/reboot/logout/suspend/hibernate require confirmation.
  Super+L uses i3lock; xss-lock provides the before-suspend integration
  if both programs are installed.
- Python 3 and iproute2 are used for hardware/network probes. Hardware that
  does not expose a compatible sensor reports N/A. Package checking uses
  checkupdates on Arch and does not refresh the system package database.
- Shared helper implementations are currently copied from the tested i3
  profile so this profile can be copied independently. A later shared
  utility consolidation is planned.

## Shortcut summary

| Shortcut | Action |
| :--- | :--- |
| Super+Return | Terminal |
| Super+D / W | App / window launcher |
| Super+T / B | File manager / browser |
| Super+Arrow | Focus directional window |
| Super+Shift+Arrow | Swap with directional window |
| Super+1…0 | Focus desktop 1…10 |
| Super+Shift+1…0 | Move window and follow |
| Super+Space / F | Toggle floating / fullscreen |
| Super+Q | Close window |
| Super+Shift+Q | Force kill (only when necessary) |
| Super+L | Lock |
| Super+Shift+E | Confirmed power menu |
| Super+Escape | Reload sxhkd |
| Super+Alt+R | Restart bspwm without resetting desktops |

## References

- [bspwm manual](https://man.archlinux.org/man/bspwm.1)
- [sxhkd manual](https://man.archlinux.org/man/sxhkd.1)
- [Polybar bspwm module](https://github.com/polybar/polybar/wiki/Module:-bspwm)
- [Local wallpaper setup](../../assets/wallpapers/)
- [Modernization status](../../docs/modernization-status.md)
