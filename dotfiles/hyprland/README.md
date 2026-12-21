# Hyprland

[Keiko Linux Lab](../../README.md) / Hyprland

Independent Wayland profile with dark purple Waybar and keyboard-centric
window management.

> **Status:** configuration modernized for the new Lua API (Hyprland 0.55+;
> reviewed against 0.57). Legacy configuration retained for 0.54. Syntax
> and mock tests passed; a real Wayland session still needs testing.

## Components

| Path | Purpose |
| :--- | :--- |
| [hyprland.lua](hypr/hyprland.lua) | Preferred configuration for Hyprland 0.55+ |
| [hyprland.conf](hypr/hyprland.conf) | Legacy Hyprlang configuration for 0.54 |
| [Waybar](waybar/config) and [CSS](waybar/style.css) | Native modules and custom hardware readings |
| [Rofi](rofi/config.rasi) | Dark launcher (Rofi 2 with native Wayland) |
| [Hyprpaper](hypr/hyprpaper.conf) | Optional local wallpaper |
| [Hyprlock](hypr/hyprlock.conf) and [Hypridle](hypr/hypridle.conf) | Locking on idle and before sleep |
| [Scripts](Scripts/) | Hardware, screenshot, power and optional launchers |
| [Packages](packages-arch.txt) | Suggested Arch/EndeavourOS dependencies |

## Version and installation

- Use `hyprland.lua` on current releases. The old Hyprlang format has been
  deprecated since 0.55. The 0.54 compatibility file is not a guarantee of
  support for older releases. Check `hyprctl version` in a Hyprland session.
- **Test in a separate Wayland session or VM**, not in an active i3 session.
  Back up existing files; do not overwrite shared Rofi/Waybar settings blindly.
- Copy the contents of `hypr/` to `~/.config/hypr/`, the contents of
  `Scripts/` to `~/.config/hypr/scripts/` (lowercase destination), and the
  `rofi/` and `waybar/` directories selectively into `~/.config/`.
  This preserves the existing repository's historical folder name while
  using a conventional installed location. The scripts must remain executable.
- The profile does not install packages, enable services, touch your display
  manager or change drivers. The suggested package file is documentation.
- Automatic monitor modes choose preferred resolution and scaling. Adapt
  actual connector names using `local.lua.example` (or `local.conf.example`
  for 0.54). Copy to the corresponding untracked filename and uncomment
  the include in the main config. The fallback layout is US; a Hungarian
  keyboard configuration is included in the examples.
- Copy a wallpaper you can use to `~/.config/hypr/wallpaper.jpg` or change
  the Hyprpaper path. Copy `session.env.example` to `session.env` and enable
  Hyprpaper explicitly. No hardcoded personal filenames are shipped.
- Hypridle and Hyprlock provide an idle/sleep lock, with no automatic
  suspend. Verify actual locking before relying on it. No authentication
  or root settings are modified. Power-changing menu operations require
  confirmation; suspend/hibernate also require Hypridle and Hyprlock.
- Optional laptop battery, backlight, GPU fan, CPU frequency, uptime and
  web launchers are available by adding their module names to Waybar.
  ChatGPT and Facebook now use the default browser, not a local browser profile.
- Print captures a selected area to the clipboard. Shift+Print saves a
  private file in the user's Pictures directory. Super+M opens Thunar;
  the old mount helper requires an explicit fstab mountpoint and never
  calls sudo automatically.
- Shared hardware helpers are currently copied from the tested i3/bspwm
  implementations to keep this profile self-contained. Consolidation
  into shared sources is planned.

## Shortcut summary

| Shortcut | Action |
| :--- | :--- |
| Super+Return | Alacritty |
| Super+D / W | App / window launcher |
| Super+B / T | Firefox / Thunar |
| Super+Arrow | Focus directional window |
| Super+Shift+Arrow | Move window |
| Super+1…0 / Super+Shift+1…0 | Focus workspace / move window and follow |
| Super+Q / V / F | Close / toggle floating / fullscreen |
| Super+P / J | Dwindle pseudo / toggle split |
| Super+L | Lock |
| Super+X / Super+Shift+E | Confirmed power menu |
| Print / Shift+Print | Screenshot to clipboard / file |
| Super+Shift+R | Reload |

## References

- [Hyprland Lua configuration](https://wiki.hypr.land/configuring/core/)
- [Lua dispatchers](https://wiki.hypr.land/configuring/core/dispatchers/)
- [Legacy 0.54 configuration](https://wiki.hypr.land/0.54.0/configuring/start/)
- [Hypridle](https://wiki.hypr.land/hypr-ecosystem/user/hypridle/)
- [Waybar workspaces](https://man.archlinux.org/man/waybar-hyprland-workspaces.5.en)
- [Local wallpaper setup](../../assets/wallpapers/)
