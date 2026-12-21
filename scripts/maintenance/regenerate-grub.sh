#!/usr/bin/env bash
# Regenerate an existing GRUB configuration; never install a bootloader.
set -euo pipefail
umask 077
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
apply=false
target=/boot/grub/grub.cfg
while (($#)); do
    case "$1" in
        --output) (($#>=2)) || fail "Missing output"; target=$2; shift 2 ;;
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        -h|--help) echo 'Usage: regenerate-grub.sh [--output EXISTING_GRUB_CFG] [--apply]'; exit 0 ;;
        *) fail "Unknown option: $1" ;;
    esac
done
[[ "$target" == /* && -f "$target" && ! -L "$target" ]] || fail "Choose an existing regular GRUB configuration (absolute path, not symlink)."
# Check parents too; never write through an unexpected mount alias or symlink.
[[ "$(realpath -e -- "$target")" == "$target" ]] || fail "Use the canonical path."
[[ "${target##*/}" == grub.cfg ]] || fail "Target must be named grub.cfg."
for cmd in grub-mkconfig grub-script-check findmnt; do command -v "$cmd" >/dev/null || fail "Missing $cmd"; done
printf 'Existing GRUB configuration: %s\n' "$target"
findmnt -T "$target" || fail "Cannot identify its filesystem."
printf '%s\n' 'Verify that the intended boot filesystem is mounted. No grub-install or reboot.'
if ! "$apply"; then echo 'Dry run: no configuration generated or changed.'; exit 0; fi
((EUID==0)) || fail "Root required for generating the live GRUB configuration."
dir=${target%/*}
tmp=$(mktemp -d "$dir/.keiko-grub.XXXXXXXX")
trap 'rm -f -- "$tmp/grub.cfg" "$tmp/grub.cfg.new"; rmdir -- "$tmp" 2>/dev/null || true' EXIT
grub-mkconfig -o "$tmp/grub.cfg"
[[ -s "$tmp/grub.cfg" ]] || fail "Generated configuration is empty."
grub-script-check "$tmp/grub.cfg"
grep -Eq '^[[:space:]]*menuentry[[:space:]]' "$tmp/grub.cfg" || fail "No boot menu entries detected; existing configuration retained."
# Only publish after syntax validation and successful backup; keep original
# ownership and file mode. This cannot prove that the system will boot.
backup=$(mktemp "$dir/grub.cfg.backup.XXXXXXXX")
cp --preserve=mode,ownership,timestamps -- "$target" "$backup"
chmod --reference="$target" "$tmp/grub.cfg"
chown --reference="$target" "$tmp/grub.cfg"
mv -T -- "$tmp/grub.cfg" "$target"
printf 'Generated configuration installed: %s\nBackup: %s\n' "$target" "$backup"
echo 'Syntax verified, not boot-tested. Keep a working boot/recovery option.'
