#!/usr/bin/env bash
# Original source: https://gitlab.com/Nmoleo/i3-volume-brightness-indicator
# brightnessctl adaptation: joekamprad (Aug 2025).
# Modified 2026-12-20: dependency checks, bounded volume, guarded arithmetic
# and an immediate i3blocks update after a successful hotkey action.
set -u
export LC_ALL=C
sink=@DEFAULT_SINK@
volume_step=1
brightness_step=5
get_volume() {
    pactl get-sink-volume "$sink" 2>/dev/null | awk 'match($0,/[0-9]+%/){print substr($0,RSTART,RLENGTH-1);exit}'
}
notify_value() {
    local title="$1" value="$2" tag="$3" message="$4"
    if command -v notify-send >/dev/null 2>&1; then
        notify-send -t 1000 -h "int:value:$value" -h "string:x-dunst-stack-tag:$tag" "$title" "$message" >/dev/null 2>&1 || true
    fi
}
case "${1:-}" in
    volume_up|volume_down|volume_mute)
        command -v pactl >/dev/null 2>&1 || exit 0
        vol=$(get_volume)
        [[ "$vol" =~ ^[0-9]+$ ]] || exit 0
        case "$1" in
            volume_up)
                pactl set-sink-mute "$sink" 0 >/dev/null 2>&1 || exit 1
                if ((vol<100)); then
                    target=$((vol+volume_step)); ((target<=100)) || target=100
                    pactl set-sink-volume "$sink" "$target%" >/dev/null 2>&1 || exit 1
                fi ;;
            volume_down)
                target=$((vol-volume_step)); ((target>=0)) || target=0
                pactl set-sink-volume "$sink" "$target%" >/dev/null 2>&1 || exit 1 ;;
            volume_mute)
                pactl set-sink-mute "$sink" toggle >/dev/null 2>&1 || exit 1 ;;
        esac
        vol=$(get_volume)
        if [[ "$vol" =~ ^[0-9]+$ ]]; then
            mute=$(pactl get-sink-mute "$sink" 2>/dev/null | awk '{print $NF; exit}')
            indicator=$vol; ((indicator<=100)) || indicator=100
            message="$vol%"; [[ "$mute" != yes ]] || message="Muted ($vol%)"
            notify_value Volume "$indicator" keiko-volume "$message"
        fi
        if command -v pkill >/dev/null 2>&1; then pkill -RTMIN+10 -u "$UID" -x i3blocks >/dev/null 2>&1 || true; fi ;;
    brightness_up|brightness_down)
        command -v brightnessctl >/dev/null 2>&1 || exit 0
        if [[ "$1" == brightness_up ]]; then
            brightnessctl --class=backlight s "+$brightness_step%" >/dev/null 2>&1 || exit 0
        else
            # Do not request a zero brightness value; hardware minimum varies.
            brightnessctl --class=backlight --min-value=1 s "$brightness_step%-" >/dev/null 2>&1 || exit 0
        fi
        cur=$(brightnessctl --class=backlight g 2>/dev/null) || exit 0
        max=$(brightnessctl --class=backlight m 2>/dev/null) || exit 0
        [[ "$cur" =~ ^[0-9]+$ && "$max" =~ ^[0-9]+$ ]] && ((max>0)) || exit 0
        percent=$((100*cur/max)); notify_value Brightness "$percent" keiko-brightness "$percent%" ;;
    *) printf '%s\n' 'Unknown volume/brightness action.' >&2; exit 2 ;;
esac
