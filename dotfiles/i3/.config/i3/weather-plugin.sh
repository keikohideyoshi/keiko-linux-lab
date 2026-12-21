#!/usr/bin/env bash
# Compatibility status adapter for the canonical local weather cache.
# Normal polling is read-only. Network refresh is always explicit.
set -u

cache="$HOME/.cache/weather.txt"
refresh_failed=0
if (( $# > 1 )); then
    printf '%s\n' 'Only one argument is supported.' >&2
    exit 2
fi
case "${1:-}" in
    "") ;;
    --refresh)
        updater="$HOME/.config/weather.sh"
        before=$(stat -c '%i:%Y' -- "$cache" 2>/dev/null) || before=
        if [[ ! -x "$updater" ]] || ! timeout 30s "$updater" >/dev/null 2>&1; then
            refresh_failed=1
        else
            after=$(stat -c '%i:%Y' -- "$cache" 2>/dev/null) || after=
            # An unconfigured updater exits successfully without writing.
            if [[ -z "$after" || "$before" == "$after" ]]; then
                refresh_failed=1
            fi
        fi
        ;;
    --help|-h)
        printf '%s\n' "Usage: ${0##*/} [--refresh]"
        exit 0
        ;;
    *) printf '%s\n' 'Unknown argument; use --help.' >&2; exit 2 ;;
esac

if [[ ! -f "$cache" || ! -r "$cache" ]]; then
    if (( refresh_failed )); then
        printf 'Weather — [refresh failed]\n'
    else
        printf 'Weather —\n'
    fi
    exit 0
fi
temp=
units=
while IFS='>' read -r key value; do
    case "$key" in
        temp) temp=$value ;;
        units) units=$value ;;
    esac
done < "$cache"

if [[ ! "$temp" =~ ^-?[0-9]+([.][0-9]+)?$ ]]; then
    if (( refresh_failed )); then
        printf 'Weather — [refresh failed]\n'
    else
        printf 'Weather —\n'
    fi
    exit 0
fi
case "$units" in
    metric) unit='°C' ;;
    imperial) unit='°F' ;;
    standard) unit=' K' ;;
    *) unit=' (unit unknown)' ;;
esac

mtime=$(stat -c %Y -- "$cache" 2>/dev/null) || mtime=0
now=$(date +%s)
suffix=
if [[ ! "$mtime" =~ ^[0-9]+$ ]] || (( now < mtime || now - mtime > 7200 )); then
    suffix=' [stale]'
fi
if (( refresh_failed )); then
    suffix+=' [refresh failed]'
fi
printf 'Weather %s%s%s\n' "$temp" "$unit" "$suffix"
