# Keiko Linux Lab

![Keiko Linux Lab — Dotfiles, Automation, Linux Applications](assets/branding/keiko-linux-lab-banner.png)

A personal Linux laboratory: desktop configurations, practical automation and purpose-built applications, centered on **Arch Linux and EndeavourOS**, with additional Debian and NixOS profiles.

[Get started](#get-started) · [Applications](#applications) · [Python Essentials](#python-essentials) · [Desktop configurations](#desktop-configurations) · [Distribution profiles](#distribution-profiles) · [Automation](#automation) · [Resources](#resources)

> [!NOTE]
> **Reviewed source, not a fully tested distribution.** All retained profiles, applications and installation helpers have undergone a staged review. Static checks and fixture tests are available; real desktop sessions, package installation and privileged maintenance still need target-system verification.

---

## Applications

| Project | Purpose | Current source |
| :--- | :--- | :--- |
| [**Echo VLC**](apps/echo-vlc/) | Obsidian-themed desktop media player using VLC and yt-dlp | 0.3.3 |
| [**Endeavour Care**](apps/endeavour-care/) | Graphical system maintenance and diagnostics for Arch-based systems | 2.0.1 |

Keiko Linux Lab starts from a reviewed source snapshot, with a new Git history. Earlier project revisions remain in a separate private archive. Editable source is canonical. [Archive history](archives/README.md) records the superseded ZIP distributions; new clean release archives can be generated after final validation.

## Python Essentials

[**Python Essentials**](Python%20Essentials/) prepares an isolated Linux Python
environment for the Túlélők Földje companion apps, with native package setup
for Arch/EndeavourOS, Debian-based systems and Fedora. It combines audited
application dependencies, Qt/Tk support, the optional Playwright-managed
Chromium and offline verification. See its distribution-specific guidance.

## Desktop configurations

| Profile | Display stack | Included components |
| :--- | :--- | :--- |
| [**i3**](dotfiles/i3/) | X11 | i3blocks, Rofi, Conky, Picom, Polybar, additional desktop settings |
| [**bspwm**](dotfiles/bspwm/) | X11 | sxhkd, Polybar, Picom, Rofi |
| [**Hyprland**](dotfiles/hyprland/) | Wayland | Waybar, Hyprpaper, Rofi theme and utility scripts |
| [**XFCE**](dotfiles/xfce4/) | Desktop profile | Conky scripts and legacy system information settings |

Each profile has its own inventory, review notes and configuration locations. Choose the profile that matches your system rather than installing all profiles together.

## Distribution profiles

| Distribution | Contents |
| :--- | :--- |
| [**EndeavourOS**](distros/endeavouros/) | i3-oriented configuration, Conky, Fastfetch, terminal settings and utilities |
| [**Debian**](distros/debian/) | i3, Rofi, Conky, Fastfetch and shell settings |
| [**NixOS**](distros/nixos/) | One consolidated i3-focused system configuration example |

The [Keiko EndeavourOS Installer 1.2](installers/keiko-endeavouros/) is a preview-first post-installation setup tool, using the canonical EndeavourOS profile and optional private system inventory.

## Automation

- [Installation](scripts/installation/) — package and application installation helpers.
- [Configuration](scripts/configuration/) — display manager, GRUB and kernel tuning examples.
- [Maintenance](scripts/maintenance/) — package inventory, backup and maintenance tools.

> [!CAUTION]
> Review the [script inventory and safety notes](scripts/README.md) before running any system-changing commands. System-changing tools are preview-first; real privileged operations and hardware compatibility still require target-system review.

## Get started

```bash
git clone https://github.com/keikohideyoshi/keiko-linux-lab.git keiko-linux-lab
cd keiko-linux-lab
```

1. Select the application, distribution or desktop profile you need.
2. Read its own documentation and inspect the configuration.
3. Back up your existing settings before applying any changes. Copy only the files you have reviewed; set up local credentials and hardware overrides separately.
4. Use the documented preview or dry-run mode of installation and maintenance tools before opting into changes.

To check the repository itself (without installing a desktop):

```bash
python3 -B scripts/checks/check_repository.py
python3 -B -m unittest discover -s tests -q
```

See [validation](docs/validation.md) for requirements and the limits of these checks.

## Resources

- [Modernization and testing status](docs/modernization-status.md)
- [Repository validation and GitHub Actions](docs/validation.md)
- [Weather configuration](docs/weather-configuration.md)
- [Local wallpaper setup](assets/wallpapers/)
- [Historical archives](archives/)
- [Publishing checklist and history safety](docs/publishing.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## License

The repository includes the [GNU General Public License, version 3](LICENSE).
Individual third-party components and artwork may have separate terms; check
their provenance and license before redistribution.
