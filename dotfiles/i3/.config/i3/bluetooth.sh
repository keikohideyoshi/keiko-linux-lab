#!/usr/bin/env bash
# Optional Polybar Bluetooth indicator.
command -v bluetoothctl >/dev/null 2>&1 || exit 0
info=$(LC_ALL=C timeout 3s bluetoothctl show 2>/dev/null) || exit 0
if ! grep -Eq '^[[:space:]]*Powered: yes' <<< "$info"; then
    printf '%%{F#888888}%%{F-}\n'
elif connected=$(LC_ALL=C timeout 3s bluetoothctl devices Connected 2>/dev/null) && [[ -n "$connected" ]]; then
    printf '%%{F#807dfe}%%{F-}\n'
else
    printf '\n'
fi
