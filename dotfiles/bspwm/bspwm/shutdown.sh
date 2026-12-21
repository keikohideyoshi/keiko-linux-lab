#!/usr/bin/env bash
# Original powermenu: Copyright (C) 2025 Johannes Kamprad
# SPDX-License-Identifier: GPL-3.0-or-later
# Modified 2026-12-20: safe cancellation, theme fallback and confirmation
# for operations that end or suspend a session.
set -u
command -v rofi >/dev/null 2>&1 || exit 1
cfg="${XDG_CONFIG_HOME:-$HOME/.config}"
theme="$cfg/rofi/themes/keiko-dark.rasi"
args=(-dmenu -i -no-custom)
[[ ! -f "$theme" ]] || args+=(-theme "$theme")
cancel="  Cancel"; lock="  Lock"; logout="  Logout"
reboot="  Reboot"; shutdown="  Shutdown"
suspend="  Suspend"; hibernate="  Hibernate"
if ! chosen=$(printf '%s\n' "$cancel" "$lock" "$logout" "$reboot" "$shutdown" "$suspend" "$hibernate" |
    rofi "${args[@]}" -p "Power Menu"); then exit 0; fi
case "$chosen" in
    "$cancel"|"") exit 0 ;;
    "$lock")
        if command -v i3lock >/dev/null 2>&1; then exec i3lock --nofork -c 1a1a1a; fi
        exit 1 ;;
    "$logout"|"$reboot"|"$shutdown"|"$suspend"|"$hibernate")
        if ! confirm=$(printf '%s\n' "No" "Yes" | rofi "${args[@]}" -p "Confirm: $chosen"); then exit 0; fi
        [[ "$confirm" == Yes ]] || exit 0 ;;
    *) exit 0 ;;
esac
case "$chosen" in
    "$logout") bspc quit ;;
    "$reboot") systemctl reboot ;;
    "$shutdown") systemctl poweroff ;;
    "$suspend") systemctl suspend ;;
    "$hibernate") systemctl hibernate ;;
esac
