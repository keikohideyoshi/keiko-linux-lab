#!/usr/bin/env bash
# Conservative Arch/EndeavourOS cache cleanup. Preview is the default.
set -euo pipefail
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
usage() {
    printf '%s\n' 'Usage: cleaner.sh [--keep N (>=3)] [--journal-size 500M|1G] [--apply]' \
        'Preview by default. Root is needed only for --apply.' \
        'No /tmp deletion, orphan removal, AUR cleanup, or full cache purge.'
}
apply=false
keep=3
journal=""
while (($#)); do
    case "$1" in
        --keep) (($#>=2)) || fail "Missing count"; keep=$2; shift 2 ;;
        --journal-size) (($#>=2)) || fail "Missing size"; journal=$2; shift 2 ;;
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done
[[ "$keep" =~ ^[0-9]{1,3}$ ]] && ((10#$keep>=3)) || fail "Keep at least three cached versions."
keep=$((10#$keep))
if [[ -n "$journal" ]]; then
    [[ "$journal" =~ ^([1-9][0-9]{0,3})(M|G)$ ]] || fail "Use a positive size in M or G (e.g. 500M)."
    if [[ "${BASH_REMATCH[2]}" == M ]]; then
        ((10#${BASH_REMATCH[1]}>=200)) || fail "Keep at least 200M of journal history."
    fi
fi
command -v pacman >/dev/null && command -v paccache >/dev/null || fail "Arch pacman and pacman-contrib are required."
if [[ -n "$journal" ]]; then command -v journalctl >/dev/null || fail "Missing journalctl"; fi
printf 'Package cache candidates (keep %s versions):\n' "$keep"
paccache -d -k "$keep"
# List only; an empty list may be returned with status 1 by pacman.
printf '\n%s\n' 'Orphan candidates for manual review (never removed by this script):'
if ! pacman -Qtdq; then printf '%s\n' '(none reported, or query failed)'; fi
if command -v journalctl >/dev/null; then journalctl --disk-usage || true; fi
if [[ -n "$journal" ]]; then printf 'Optional journal vacuum target: %s (archived journals only)\n' "$journal"; fi
if ! "$apply"; then printf '%s\n' 'Dry run: no cleanup performed.'; exit 0; fi
((EUID==0)) || fail "Run with root privileges only after reviewing the preview."
paccache -r -k "$keep"
if [[ -n "$journal" ]]; then journalctl --vacuum-size="$journal"; fi
printf '%s\n' 'Requested cleanup finished. No orphan packages or temporary files were removed.'
