# XFCE

[Keiko Linux Lab](../../README.md) / XFCE

A lightweight resource collection for XFCE (especially Linux Mint XFCE or
Arch/EndeavourOS). It adds a Hungarian desktop monitor and system information
appearance; it is **not** a full desktop, panel or session replacement.

> **Status:** Conky configuration, cross-distribution status helpers and
> privacy-safe calendar modernized. Lua/shell/Python syntax and mock tests
> passed; actual XFCE X11 rendering still requires testing.

## Components

| Path | Purpose |
| :--- | :--- |
| [Conky current](conky/.conkyrc) | For Conky 1.23+ (modern window-color API) |
| [Conky legacy](conky/conky-legacy.conf) | For older modern-Lua builds including 1.19.x |
| [Conky launcher](conky/start.sh) | Selects version-specific configuration |
| [Hardware helper](conky/hardware_status.py) | CPU/GPU, frequency, fan, network and weather |
| [System status](conky/system-status.py) | Distribution name, CPU model and read-only package counts |
| [Weather](conky/weather.sh) | Existing credential-local weather updater |
| [Calendar](conky/calendar-status.py) | Optional untracked A/B schedule |
| [Fastfetch](fastfetch/config.jsonc) | Preferred maintained system-info profile |
| [Legacy Neofetch](neofetch/config.conf) | Small offline-only fallback; not recommended for new installations |

## Installation and testing

- Back up your existing `~/.config/conky` and Fastfetch configuration.
  Copy the contents of the repository's `conky/` directory selectively into
  `~/.config/conky/` (include the hidden `.conkyrc`). This keeps the original
  repo filename. Optionally install `.conkyrc` as `conky.conf`.
- Use `bash ~/.config/conky/start.sh` to choose the right variant. It does
  not kill other widgets; stop an existing Conky instance yourself before
  starting another one. The profile targets XFCE on X11.
- Conky 1.23 introduced the new color/alpha options, replacing legacy
  ARGB configuration. The selector supports both. The older Linux Mint
  Ubuntu-Noble-based version and the current Arch version use different
  window options but identical widget text.
- For optional autostart, use XFCE Settings → Session and Startup →
  Application Autostart and add the launcher using its full absolute path
  (e.g. `/home/your-user/.config/conky/start.sh`). Do not enable it until
  you have verified rendering.
- Adjust widget position and width in both variants if necessary. Distributions
  and display configurations differ; no panel, window layout or wallpaper is
  overwritten.
- Dependencies: Conky with X11 support, Python 3 (3.10+), iproute2,
  Noto Sans, Bash. Weather needs curl and jq plus the local API settings;
  playerctl is optional. On Arch, install pacman-contrib for checkupdates.
  On Mint/Debian/Ubuntu, APT reads its existing local package indexes.
  Package counts do **not** install packages, run sudo, or refresh APT.
  APT lists may be out of date; missing metadata and command failures
  are shown instead of a misleading zero.
- Set up weather following [the local weather guide](../../docs/weather-configuration.md).
  The helper refreshes only if credentials are configured, and identifies old
  cached data. Temperature and wind units reflect the cached request.
- Calendar widgets are not run by default. To enable them, use the generic
  [schedule example](../i3/.config/keiko-lab/schedule.json.example) and create
  `~/.config/keiko-lab/schedule.json` privately. Do not commit this file.
  Keep all personal schedule values outside the public repository.
- Use Fastfetch for new installations. The original Neofetch upstream is
  archived, so the legacy configuration is retained only for convenience.
  No public IP lookups or profile-specific absolute home paths are included.

## References

- [Current Conky settings](https://conky.cc/config_settings)
- [Conky variables](https://conky.cc/variables)
- [APT manual](https://manpages.debian.org/trixie/apt/apt.8.en.html)
- [Fastfetch](https://github.com/fastfetch-cli/fastfetch)
- [Local wallpaper setup](../../assets/wallpapers/)
