#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$here/../lib/arch-install.sh"
mode=; target=; directory=; apply=0; reviewed=0; install=0
while (( $# )); do
    case $1 in
        --fetch|--build)
            (( $# >= 2 )) && [[ -z $mode ]] || arch_fail "Select exactly one mode and target."
            mode=$1; target=$2; shift 2;;
        --directory)
            (( $# >= 2 )) || arch_fail "Missing directory."
            directory=$2; shift 2;;
        --reviewed) reviewed=1; shift;;
        --install) install=1; shift;;
        --apply) apply=1; shift;;
        -h|--help)
            printf '%s\n' "Usage: $0 --fetch PACKAGE --directory EXISTING_DIR [--apply]" \
                "       $0 --build CHECKOUT [--reviewed] [--install] [--apply]"
            exit;;
        *) arch_fail "Unknown option: $1";;
    esac
done
[[ -n $mode ]] || arch_fail "Choose --fetch or --build; see --help."
(( EUID != 0 )) || arch_fail "AUR operations must not run as root."
command -v git >/dev/null || arch_fail "Git is required."
if [[ $mode == --fetch ]]; then
    arch_name "$target" || arch_fail "Invalid AUR package base."
    [[ -n $directory && -d $directory ]] || arch_fail "Select an existing --directory outside the repository."
    (( ! reviewed && ! install )) || arch_fail "Build flags are not fetch options."
    directory=$(realpath -e -- "$directory")
    url="https://aur.archlinux.org/$target.git"
    printf 'Fetch %s into a new unique directory under %s\n' "$url" "$directory"
    (( apply )) || { echo "Preview only; nothing downloaded."; exit; }
    checkout=$(mktemp -d "$directory/aur-$target.XXXXXXXX")
    printf 'Checkout: %s\n' "$checkout"
    git clone -- "$url" "$checkout"
    echo "Review PKGBUILD, install scripts, patches, download sources and all other files before building."
else
    [[ -z $directory ]] || arch_fail "--directory is a fetch option."
    checkout=$(realpath -e -- "$target")
    [[ -d $checkout && -f $checkout/PKGBUILD && ! -L $checkout/PKGBUILD ]] || arch_fail "Expected a checkout containing a regular PKGBUILD."
    root=$(git -C "$checkout" rev-parse --show-toplevel) || arch_fail "Not a Git checkout."
    [[ $root == "$checkout" ]] || arch_fail "Select the checkout root."
    url=$(git -C "$checkout" config --get remote.origin.url) || arch_fail "Missing origin."
    [[ $url =~ ^https://aur\.archlinux\.org/[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*\.git$ ]] || arch_fail "Unexpected AUR origin."
    printf 'Checkout: %s\nOrigin: %s\n' "$checkout" "$url"
    git -C "$checkout" log -1 --format='Commit: %H'
    git -C "$checkout" status --short
    args=(--syncdeps)
    (( ! install )) || args+=(--install)
    printf 'Plan: makepkg'; printf ' %q' "${args[@]}"; printf '\n'
    (( apply )) || { echo "Preview only; nothing built."; exit; }
    (( reviewed )) || arch_fail "Inspect the complete source and confirm --reviewed."
    arch_require_pacman
    pacman -Q base-devel >/dev/null || arch_fail "Install base-devel and perform a full system upgrade first."
    command -v makepkg >/dev/null || arch_fail "makepkg not found."
    echo "Keep the checkout, build output and normal package-manager confirmation. Never build as root."
    cd -- "$checkout"
    makepkg "${args[@]}"
fi
