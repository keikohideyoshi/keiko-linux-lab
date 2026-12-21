#!/usr/bin/env bash
# Export explicit native and foreign package names, not package versions.
set -euo pipefail
umask 077
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
out=.
while (($#)); do
    case "$1" in
        --output) (($#>=2)) || fail "Missing directory"; out=$2; shift 2 ;;
        -h|--help) echo 'Usage: export-packages.sh [--output EXISTING_DIRECTORY]'; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done
command -v pacman >/dev/null || fail "pacman is required."
[[ -d "$out" ]] || fail "Output directory must already exist."
out=$(realpath -e -- "$out")
# Use a unique private output directory; no existing list is overwritten.
dir=$(mktemp -d "$out/packages-$(date +%Y-%m-%d_%H-%M-%S)-XXXXXXXX")
done_flag=false
cleanup() { if ! "$done_flag"; then rm -f -- "$dir"/{all,official,foreign}.txt "$dir/.error" "$dir/.combined"; rmdir -- "$dir"; fi; }
trap cleanup EXIT
query() {
    local flags=$1 file=$2 status=0
    LC_ALL=C pacman "$flags" > "$file" 2> "$dir/.error" || status=$?
    if ((status!=0)) && ! { ((status==1)) && [[ ! -s "$file" && ! -s "$dir/.error" ]]; }; then
        cat -- "$dir/.error" >&2
        fail "Package query failed: $flags"
    fi
    LC_ALL=C sort -u -o "$file" "$file"
}
query -Qqe "$dir/all.txt"
[[ -s "$dir/all.txt" ]] || fail "No explicit packages reported; refusing an empty export."
query -Qqen "$dir/official.txt"
query -Qqem "$dir/foreign.txt"
LC_ALL=C sort -u "$dir/official.txt" "$dir/foreign.txt" > "$dir/.combined"
cmp -s "$dir/all.txt" "$dir/.combined" || fail "Package lists disagree; database may have changed. Retry."
if [[ -n "$(LC_ALL=C comm -12 "$dir/official.txt" "$dir/foreign.txt")" ]]; then fail "Native/foreign lists overlap."; fi
rm -f -- "$dir/.error" "$dir/.combined"
done_flag=true
printf 'Exported explicit package lists: %s\n' "$dir"
wc -l "$dir"/{all,official,foreign}.txt
printf '%s\n' 'Foreign does not necessarily mean AUR; review before reinstalling.'
