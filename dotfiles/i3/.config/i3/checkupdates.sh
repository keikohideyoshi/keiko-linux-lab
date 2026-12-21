#!/usr/bin/env bash
# checkupdates uses a separate package DB; never refresh the system DB here.
command -v checkupdates >/dev/null 2>&1 || { printf 'N/A\n'; exit 0; }
output=$(timeout 60s checkupdates 2>/dev/null)
case $? in
    0) printf '%s\n' "$output" | awk 'NF { n++ } END { print n+0 }' ;;
    2) printf '0\n' ;;
    *) printf 'N/A\n' ;;
esac
