#!/usr/bin/env bash
command -v hyprlock >/dev/null || { echo "Hyprlock is unavailable." >&2; exit 1; }
pgrep -u "$UID" -x hyprlock >/dev/null 2>&1 && exit 0
exec hyprlock --no-fade-in
