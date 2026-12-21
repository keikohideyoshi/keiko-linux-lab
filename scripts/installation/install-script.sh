#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$here/../lib/arch-install.sh"
apply=0
profiles=()
while (( $# )); do
    case $1 in
        --profile)
            (( $# >= 2 )) || arch_fail "Missing profile."
            case $2 in base|desktop|applications) profiles+=("$2");; *) arch_fail "Unknown profile: $2";; esac
            shift 2;;
        --apply) apply=1; shift;;
        -h|--help)
            echo "Usage: $0 [--profile base|desktop|applications]... [--apply]"
            echo "Default: base. Preview only unless --apply is given."
            exit;;
        *) arch_fail "Unknown option: $1";;
    esac
done
(( ${#profiles[@]} )) || profiles=(base)
packages=()
for profile in "${profiles[@]}"; do
    printf 'Profile: %s\n' "$profile"
    while IFS= read -r line || [[ -n $line ]]; do
        line=${line%%#*}
        read -r -a entries <<< "$line"
        if (( ${#entries[@]} )); then packages+=("${entries[@]}"); fi
    done < "$here/packages/$profile.txt"
done
arch_plan_install "$apply" "${packages[@]}"
