#!/usr/bin/env bash
# Preview a Pacman package list, then optionally install native targets
# with a full system update. Never run an AUR helper automatically.
set -euo pipefail
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
apply=false
skip=false
file=""
while (($#)); do
    case "$1" in
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        --skip-unavailable) skip=true; shift ;;
        -h|--help) echo 'Usage: import-packages.sh FILE [--apply] [--skip-unavailable]'; exit 0 ;;
        -*) fail "Unknown option: $1" ;;
        *) [[ -z "$file" ]] || fail "Choose one package list."; file=$1; shift ;;
    esac
done
[[ -n "$file" && -f "$file" && -r "$file" ]] || fail "Provide a readable package list."
command -v pacman >/dev/null || fail "pacman is required."
export LC_ALL=C
declare -A requested=() available=()
while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [[ -z "$line" || "$line" == \#* ]] && continue
    [[ "$line" =~ ^[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*$ ]] || fail "Invalid package name in list."
    requested["$line"]=1
done < "$file"
(("${#requested[@]}")) || fail "Package list is empty."
# Query only the local repository databases: no refresh in preview.
db=$(pacman -Slq) || fail "Local sync database query failed."
[[ -n "$db" ]] || fail "No local repository catalog."
while IFS= read -r pkg; do
    [[ "$pkg" =~ ^[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*$ ]] && available["$pkg"]=1
done <<< "$db"
mapfile -t sorted < <(printf '%s\n' "${!requested[@]}" | sort)
native=()
missing=()
for pkg in "${sorted[@]}"; do
    if [[ -v 'available[$pkg]' ]]; then native+=("$pkg"); else missing+=("$pkg"); fi
done
printf 'Repository targets (%s):\n' "${#native[@]}"
(("${#native[@]}")) && printf '  %s\n' "${native[@]}"
printf 'Unavailable in local catalogs (%s):\n' "${#missing[@]}"
(("${#missing[@]}")) && printf '  %s\n' "${missing[@]}"
if ! "$apply"; then echo 'Dry run: no package databases refreshed or packages installed.'; exit 0; fi
((EUID==0)) || fail "Use root only after reviewing the preview."
(("${#native[@]}")) || fail "No repository targets."
if (("${#missing[@]}")) && ! "$skip"; then fail "Review unavailable packages or explicitly select --skip-unavailable."; fi
# Start a single full upgrade transaction, with Pacman's ordinary prompts.
# A stale local catalog may still result in a failed transaction; report it.
pacman -Syu --needed -- "${native[@]}"
printf '%s\n' 'Repository transaction completed. Foreign/unavailable packages were not installed.'
