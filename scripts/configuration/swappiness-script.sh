#!/usr/bin/env bash
# Explicitly set a persistent swappiness drop-in, with optional live change.
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib/safe-config.sh"
target=/etc/sysctl.d/90-keiko-swappiness.conf
marker='# Managed by Keiko Linux Lab: vm.swappiness'
apply=false
now=false
action=""
value=""
while (($#)); do
    case "$1" in
        --value)
            (($#>=2)) && [[ -z "$action" ]] || keiko_fail "Supply one value."
            action=set; value=$2; shift 2 ;;
        --remove) [[ -z "$action" ]] || keiko_fail "Choose one action."; action=remove; shift ;;
        --now) now=true; shift ;;
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        -h|--help) echo 'Usage: swappiness-script.sh (--value 0..200 [--now] | --remove) [--apply]'; exit 0 ;;
        *) keiko_fail "Unknown option: $1" ;;
    esac
done
[[ -n "$action" ]] || keiko_fail "Choose a value or --remove."
command -v sysctl >/dev/null || keiko_fail "Missing sysctl."
keiko_check_target "$target" "$marker"
current=$(sysctl -n vm.swappiness) || keiko_fail "Cannot query vm.swappiness."
printf 'Current live vm.swappiness: %s\n' "$current"
if [[ "$action" == set ]]; then
    [[ "$value" =~ ^[0-9]{1,3}$ ]] && ((10#$value<=200)) || keiko_fail "Modern Linux swappiness range is 0..200."
    value=$((10#$value))
    content=$(printf '%s\nvm.swappiness = %s\n' "$marker" "$value")
    printf 'Would write %s:\n%s\n' "$target" "$content"
    if "$now"; then printf 'Would also set the running value to %s.\n' "$value"; fi
else
    ! "$now" || keiko_fail "--now cannot be combined with --remove."
    printf 'Would remove only %s; live value is not reset.\n' "$target"
fi
echo 'Other sysctl files may override this setting; choose a value for your swap/storage/workload.'
if ! "$apply"; then echo 'Dry run: no changes.'; exit 0; fi
((EUID==0)) || keiko_fail "Root required for applying the reviewed change."
if [[ "$action" == set ]]; then
    keiko_write "$target" "$marker" "$content"
    if "$now"; then sysctl -w "vm.swappiness=$value"; fi
else
    keiko_remove "$target" "$marker"
fi
echo 'Finished. Other kernel settings were not reapplied.'
