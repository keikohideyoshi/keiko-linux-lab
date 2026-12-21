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
        exec "$(dirname -- "$0")/lock.sh" ;;
    "$logout"|"$reboot"|"$shutdown"|"$suspend"|"$hibernate")
        if ! confirm=$(printf '%s\n' "No" "Yes" | rofi "${args[@]}" -p "Confirm: $chosen"); then exit 0; fi
        [[ "$confirm" == Yes ]] || exit 0 ;;
    *) exit 0 ;;
esac
case "$chosen" in
    "$logout")
        if command -v hyprshutdown >/dev/null; then
            hyprshutdown
        elif [[ "${KEIKO_HYPRLAND_LUA:-0}" == 1 ]]; then
            hyprctl dispatch 'hl.dsp.exit()'
        else
            hyprctl dispatch exit
        fi ;;
    "$reboot") systemctl reboot ;;
    "$shutdown") systemctl poweroff ;;
    "$suspend"|"$hibernate")
        if ! command -v hyprlock >/dev/null || ! pgrep -u "$UID" -x hypridle >/dev/null; then
            echo "Hypridle and Hyprlock must be running/installed before sleep." >&2
            exit 1
        fi
        if [[ "$chosen" == "$suspend" ]]; then systemctl suspend
        else systemctl hibernate; fi ;;
esac
