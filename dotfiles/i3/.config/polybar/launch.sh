#!/usr/bin/env bash
# Launch one bar per detected monitor; only the primary owns a system tray.
# Explicit --restart requests IPC shutdown of existing Polybar instances.
set -euo pipefail
command -v polybar >/dev/null || { echo "Polybar is not installed." >&2; exit 1; }
config="$(dirname -- "$0")/config.ini"
[[ -r "$config" ]] || exit 1
if [[ "${1:-}" == --restart ]]; then
    command -v polybar-msg >/dev/null || exit 1
    polybar-msg cmd quit >/dev/null 2>&1 || true
    for attempt in {1..20}; do
        pgrep -u "$UID" -x polybar >/dev/null || break
        sleep 0.25
    done
elif [[ $# -ne 0 ]]; then
    echo "Usage: launch.sh [--restart]" >&2
    exit 2
fi
if pgrep -u "$UID" -x polybar >/dev/null; then
    echo "Polybar already running. Use --restart to request IPC shutdown." >&2
    exit 1
fi
output=$(polybar --list-monitors)
monitors=()
primary=""
while IFS= read -r line; do
    [[ "$line" == *:* ]] || continue
    monitor="${line%%:*}"
    [[ -n "$monitor" ]] || continue
    monitors+=("$monitor")
    [[ "$line" != *"(primary)"* ]] || primary="$monitor"
done <<< "$output"
if (( ${#monitors[@]} == 0 )); then
    echo "No Polybar monitor found." >&2
    exit 1
fi
primary="${primary:-${monitors[0]}}"
# Stop only the jobs started by this launcher, never unrelated programs.
stop_children() {
    local child running
    running=$(jobs -pr)
    for child in $running; do kill "$child" 2>/dev/null || true; done
    wait || true
}
trap 'stop_children; exit 0' INT TERM
for monitor in "${monitors[@]}"; do
    bar=keiko-secondary
    [[ "$monitor" != "$primary" ]] || bar=keiko
    MONITOR="$monitor" polybar --reload --config="$config" "$bar" &
done
wait
