#!/usr/bin/env bash
# Wayland region screenshot. Default clipboard; --save writes a private PNG.
set -euo pipefail
[[ $# -le 1 && ( $# -eq 0 || "${1:-}" == --save ) ]] || exit 2
for cmd in grim slurp; do command -v "$cmd" >/dev/null || exit 1; done
if [[ "${1:-}" != --save ]]; then command -v wl-copy >/dev/null || exit 1; fi
region=$(slurp) || exit 0
[[ -n "$region" ]] || exit 0
if [[ "${1:-}" == --save ]]; then
    dir="$HOME/Pictures"
    if command -v xdg-user-dir >/dev/null; then
        candidate=$(xdg-user-dir PICTURES 2>/dev/null) || candidate=""
        [[ -z "$candidate" ]] || dir="$candidate"
    fi
    mkdir -p -- "$dir"
    path=$(mktemp --suffix=.png "$dir/keiko-screenshot-XXXXXX")
    if ! grim -g "$region" "$path"; then rm -f -- "$path"; exit 1; fi
    printf '%s\n' "$path"
    if command -v notify-send >/dev/null; then notify-send "Screenshot saved" "$path" || true; fi
else
    # Stage privately, so a failed capture cannot overwrite the clipboard.
    path=$(mktemp --suffix=.png)
    trap 'rm -f -- "$path"' EXIT
    grim -g "$region" "$path"
    wl-copy --type image/png < "$path"
fi
