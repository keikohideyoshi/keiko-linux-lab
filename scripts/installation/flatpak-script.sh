#!/usr/bin/env bash
set -euo pipefail
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
scope=--user; apply=0; add=0; apps=()
while (( $# )); do
    case $1 in
        --user|--system) scope=$1; shift;;
        --add-flathub) add=1; shift;;
        --apply) apply=1; shift;;
        --app)
            (( $# >= 2 )) || die "Missing application ID."
            [[ $2 =~ ^[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_][A-Za-z0-9_-]*){2,}$ ]] || die "Invalid application ID: $2"
            apps+=("$2"); shift 2;;
        -h|--help)
            echo "Usage: $0 [--user|--system] [--app APP_ID]... [--add-flathub] [--apply]"
            exit;;
        *) die "Unknown option: $1";;
    esac
done
command -v flatpak >/dev/null || die "Install Flatpak through your distribution first."
[[ $scope != --user || $EUID != 0 ]] || die "Use your normal desktop account for user-scoped Flatpak."
(( ${#apps[@]} )) || apps=(com.valvesoftware.Steam com.usebottles.bottles com.github.tchx84.Flatseal com.spotify.Client)
remote_url() {
    local rows
    rows=$(flatpak remotes "$scope" --columns=name,url) || return
    awk '$1=="flathub"{print $2}' <<< "$rows"
}
trusted_url() {
    [[ $1 == https://dl.flathub.org/repo/ || $1 == https://dl.flathub.org/repo || $1 == https://flathub.org/repo/ || $1 == https://flathub.org/repo ]]
}
url=$(remote_url) || die "Cannot inspect configured remotes."
printf 'Scope: %s\nApplications:\n' "$scope"
printf '  %s\n' "${apps[@]}"
if [[ -n $url ]]; then
    trusted_url "$url" || die "Existing flathub remote has an unexpected URL; inspect it manually."
else
    (( add )) || die "Flathub is missing. Review and select --add-flathub explicitly."
    echo "Plan: add Flathub from https://dl.flathub.org/repo/flathub.flatpakrepo"
fi
printf 'Plan: flatpak install %s flathub' "$scope"; printf ' %q' "${apps[@]}"; printf '\n'
(( apply )) || { echo "Preview only; no remote or app changed."; exit; }
if [[ -z $url ]]; then
    flatpak remote-add "$scope" --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    url=$(remote_url) || die "Cannot verify the newly added remote."
    trusted_url "$url" || die "Unexpected remote URL after adding Flathub."
fi
flatpak install "$scope" flathub "${apps[@]}"
