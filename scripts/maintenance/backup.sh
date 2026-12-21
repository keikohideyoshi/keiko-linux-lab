#!/usr/bin/env bash
# Keiko Linux Lab - create a private, verified file-level backup.
set -euo pipefail
umask 077
usage() {
    cat <<'EOF'
Usage: backup.sh --destination DIRECTORY [--source PATH ...] [--exclude PATTERN ...] [--apply]
Default paths: /etc, /home, /var. Preview by default.
Archives are sensitive. Use a private, trusted destination (prefer encrypted external storage).
The archive skips nested mount points and common caches. It is not a bootable image
or an application-consistent snapshot. Stop applications/databases or use their backup tools.
EOF
}
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
apply=false
dest=""
sources=()
excludes=('home/*/.cache' 'var/cache')
while (($#)); do
    case "$1" in
        --destination) (($#>=2)) || fail "Missing destination"; dest=$2; shift 2 ;;
        --source) (($#>=2)) || fail "Missing source"; sources+=("$2"); shift 2 ;;
        --exclude) (($#>=2)) || fail "Missing exclusion"; excludes+=("$2"); shift 2 ;;
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done
[[ -n "$dest" && -d "$dest" ]] || fail "Choose an existing backup destination."
(("${#sources[@]}")) || sources=(/etc /home /var)
for cmd in realpath tar gzip stat mktemp date ln; do command -v "$cmd" >/dev/null || fail "Missing command: $cmd"; done
dest=$(realpath -e -- "$dest")
[[ -d "$dest" ]] || fail "Destination must be a directory."
relative=()
for source in "${sources[@]}"; do
    [[ -e "$source" ]] || fail "Missing source: $source"
    resolved=$(realpath -e -- "$source")
    [[ "$resolved" != / ]] || fail "Whole-root backups are not supported; choose explicit paths."
    if [[ "$dest" == "$resolved" || "$dest" == "$resolved/"* ]]; then
        fail "Destination is within source: $resolved"
    fi
    relative+=("${resolved#/}")
done
args=(--one-file-system --acls --xattrs --numeric-owner)
for pattern in "${excludes[@]}"; do args+=(--exclude="$pattern"); done
printf 'Destination: %s\nSources (relative to /):\n' "$dest"
printf '  %q\n' "${relative[@]}"
printf 'Exclusions:\n'
printf '  %q\n' "${excludes[@]}"
if ! "$apply"; then printf '%s\n' 'Dry run: no archive was created.'; exit 0; fi
# Do not create a second staging copy of the input. Verify the archive before
# publishing it under a unique final name. Never overwrite an existing backup.
tmp=$(mktemp "$dest/.keiko-backup.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
[[ "$(stat -c %a -- "$tmp")" == 600 ]] || fail "Destination does not provide private file permissions."
final="$dest/system_backup_$(date +%Y-%m-%d_%H-%M-%S)_${tmp##*.}.tar.gz"
tar "${args[@]}" -czf "$tmp" -C / -- "${relative[@]}"
gzip -t "$tmp"
tar -tzf "$tmp" >/dev/null
# Hard link publication is atomic and refuses existing targets; FAT/exFAT
# does not support hard links, so we refuse there instead of overwriting.
ln -- "$tmp" "$final" || fail "Cannot safely publish the archive; use a Linux filesystem supporting hard links."
printf 'Archive created and listing verified: %s\n' "$final"
printf '%s\n' 'Test extraction into a separate directory before relying on this backup.'
