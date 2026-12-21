#!/usr/bin/env bash
# Read-only dependency report. No network, root, installation or compositor.
set -u
required=(i3 i3blocks i3lock xss-lock rofi xfce4-terminal thunar chromium python3 perl mpstat ip pactl pgrep)
optional=(conky checkupdates fakeroot fastfetch dunst dex picom xcompmgr xrandr xset feh flameshot yad jq curl brightnessctl playerctl pavucontrol notify-send scrot magick git powerprofilesctl nmcli)
missing=0
printf '%s\n' 'Required commands for the full Keiko i3 profile:'
for cmd in "${required[@]}"; do
    if command -v "$cmd" >/dev/null 2>&1; then
        printf '  OK       %s\n' "$cmd"
    else
        printf '  MISSING  %s\n' "$cmd"
        ((missing+=1))
    fi
done
printf '\n%s\n' 'Optional feature commands (missing ones may disable individual features):'
for cmd in "${optional[@]}"; do
    if command -v "$cmd" >/dev/null 2>&1; then
        printf '  OK       %s\n' "$cmd"
    else
        printf '  optional %s\n' "$cmd"
    fi
done
printf '\n%s\n' 'Review packages.txt; no packages were installed.'
printf 'Missing required commands: %s\n' "$missing"
((missing==0))
