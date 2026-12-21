#!/usr/bin/env bash
# Original source: https://gitlab.com/Nmoleo/i3-volume-brightness-indicator
# Compatibility entrypoint, no predictable /tmp cache.
set -euo pipefail
script="$(dirname -- "$0")/volume_brightness.sh"
case "${1:-}" in
    volume_*|brightness_*) exec "$script" "$1" ;;
    screen_brightness_up) exec "$script" brightness_up ;;
    screen_brightness_down) exec "$script" brightness_down ;;
    keyboard_brightness_up|keyboard_brightness_down)
        command -v brightnessctl >/dev/null || exit 0
        device="${KEIKO_KBD_BACKLIGHT:-}"
        if [[ -z "$device" ]]; then
            for path in /sys/class/leds/*::kbd_backlight; do
                [[ ! -r "$path/brightness" ]] || { device="${path##*/}"; break; }
            done
        fi
        [[ -n "$device" ]] || exit 0
        direction="20%+"
        [[ "$1" != keyboard_brightness_down ]] || direction="20%-"
        brightnessctl --class=leds --device="$device" set "$direction" >/dev/null
        cur=$(brightnessctl --class=leds --device="$device" get)
        max=$(brightnessctl --class=leds --device="$device" max)
        if [[ "$cur" =~ ^[0-9]+$ && "$max" =~ ^[0-9]+$ ]] && ((max>0)) && command -v notify-send >/dev/null; then
            percent=$((100*cur/max))
            notify-send -t 1000 -h "int:value:$percent" -h string:x-dunst-stack-tag:keiko-keyboard "Keyboard brightness" "$percent%" || true
        fi ;;
    *) echo "Unknown brightness action." >&2; exit 2 ;;
esac
