#!/usr/bin/env bash
# Manage only our own LightDM drop-in. Never upgrade packages, create users,
# grant privileges, change PAM, restart LightDM or enable another display manager.
set -euo pipefail
umask 077
source "$(dirname -- "${BASH_SOURCE[0]}")/../lib/safe-config.sh"
apply=false
action=""
username=""
target=/etc/lightdm/lightdm.conf.d/90-keiko-autologin.conf
marker='# Managed by Keiko Linux Lab: LightDM autologin'
while (($#)); do
    case "$1" in
        --enable)
            (($#>=2)) && [[ -z "$action" ]] || keiko_fail "Choose one action and supply a username."
            action=enable; username=$2; shift 2 ;;
        --disable) [[ -z "$action" ]] || keiko_fail "Choose one action."; action=disable; shift ;;
        --apply) apply=true; shift ;;
        --dry-run) apply=false; shift ;;
        -h|--help)
            echo 'Usage: lightdm-autologin.sh (--enable USER | --disable) [--apply]'
            echo 'Autologin permits access without entering a password. Preview is the default.'
            exit 0 ;;
        *) keiko_fail "Unknown option: $1" ;;
    esac
done
[[ -n "$action" ]] || keiko_fail "Choose --enable USER or --disable."
command -v lightdm >/dev/null || keiko_fail "LightDM is not installed."
[[ -d /etc/lightdm && "$(realpath -e /etc/lightdm)" == /etc/lightdm ]] || keiko_fail "Missing or noncanonical LightDM configuration directory."
dir=${target%/*}
if [[ -e "$dir" || -L "$dir" ]]; then keiko_check_target "$target" "$marker"; fi
if [[ "$action" == enable ]]; then
    [[ "$username" =~ ^[a-z_][a-z0-9_-]*$ && "$username" != root ]] || keiko_fail "Choose a normal local user."
    uid=$(id -u "$username" 2>/dev/null) || keiko_fail "User does not exist."
    min=$(awk '$1=="UID_MIN" && $2~/^[0-9]+$/ {print $2; exit}' /etc/login.defs 2>/dev/null || true)
    min=${min:-1000}
    [[ "$uid" =~ ^[0-9]+$ ]] && ((uid>=min)) && ((uid!=65534)) || keiko_fail "Refusing a system or nobody account."
    # Arch commonly requires the existing 'autologin' PAM group. Do not
    # create it or silently add a user to it; review local PAM requirements.
    if [[ -r /etc/pam.d/lightdm-autologin ]] && grep -Eq '^[^#]*ingroup[[:space:]]+autologin([[:space:]]|$)' /etc/pam.d/lightdm-autologin; then
        if ! id -nG "$username" | tr ' ' '\n' | grep -Fx autologin >/dev/null; then
            keiko_fail "Local PAM requires autologin group membership. Review and configure it manually first."
        fi
    fi
    content=$(printf '%s\n[Seat:*]\nautologin-user=%s\nautologin-user-timeout=0\nautologin-guest=false\n' "$marker" "$username")
    printf 'Would write %s:\n%s\n' "$target" "$content"
    echo 'Only use automatic login on a trusted machine: physical access can expose the session.'
else
    printf 'Would remove only the Keiko-managed file: %s\n' "$target"
    echo 'Other autologin settings or group membership remain unchanged.'
fi
echo 'The main LightDM configuration or another seat-specific file can override this drop-in.'
if ! "$apply"; then echo 'Dry run: no changes.'; exit 0; fi
((EUID==0)) || keiko_fail "Root required for applying the reviewed change."
if [[ "$action" == enable ]]; then
    if [[ ! -d "$dir" ]]; then install -d -m 755 -- "$dir"; fi
    keiko_write "$target" "$marker" "$content"
else
    if [[ -d "$dir" ]]; then keiko_remove "$target" "$marker"; else echo 'No managed settings directory.'; fi
fi
echo 'Review sudo lightdm --show-config and PAM before logging out. No display manager restart was attempted.'
