#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$here/../lib/arch-install.sh"
apply=0; multilib=0; confirmed=0; driver=
while (( $# )); do
    case $1 in
        --driver)
            (( $# >= 2 )) || arch_fail "Missing driver package."
            driver=$2; shift 2;;
        --32bit) multilib=1; shift;;
        --confirm-compatible) confirmed=1; shift;;
        --apply) apply=1; shift;;
        -h|--help)
            echo "Usage: $0 [--driver nvidia-open|nvidia-open-lts|nvidia-open-dkms] [--32bit] [--confirm-compatible] [--apply]"
            echo "Verify the exact GPU, supported driver branch and installed kernels first."
            exit;;
        *) arch_fail "Unknown option: $1";;
    esac
done
arch_require_pacman
arch_show_gpu
arch_gpu_present 0x10de || arch_fail "No NVIDIA display-class PCI device detected."
kernel_list=$(arch_kernel_bases)
[[ -n $kernel_list ]] || arch_fail "No installed kernel package bases detected; manual review required."
mapfile -t kernels <<< "$kernel_list"
printf 'Installed kernel package bases:\n'; printf '  %s\n' "${kernels[@]}"
if [[ -z $driver ]]; then
    (( ! apply )) || arch_fail "Select a compatible --driver explicitly."
    echo "Select a driver only after checking your exact GPU on NVIDIA's current supported-products list."
    echo "Open modules require supported modern GPUs; legacy branches need separate manual review."
    exit
fi
packages=("$driver" nvidia-utils nvidia-settings vulkan-icd-loader vulkan-tools)
case $driver in
    nvidia-open)
        [[ $kernel_list == linux ]] || arch_fail "nvidia-open is for the standard linux kernel alone."
        ;;
    nvidia-open-lts)
        [[ $kernel_list == linux-lts ]] || arch_fail "nvidia-open-lts is for linux-lts alone."
        ;;
    nvidia-open-dkms)
        packages+=(dkms)
        for kernel in "${kernels[@]}"; do
            if ! pacman -Q "${kernel}-headers" >/dev/null 2>&1; then
                packages+=("${kernel}-headers")
            fi
        done;;
    *) arch_fail "Unsupported driver choice: $driver";;
esac
installed=$(pacman -Qq) || arch_fail "Cannot read installed package names."
if grep -Eq '^nvidia-[0-9]+xx($|-)' <<< "$installed"; then
    arch_fail "A legacy NVIDIA branch is installed. Review its migration manually."
fi
(( ! multilib )) || packages+=(lib32-nvidia-utils lib32-vulkan-icd-loader)
if (( apply && ! confirmed )); then
    arch_fail "Verify exact GPU/driver compatibility and add --confirm-compatible before applying."
fi
echo "Review any driver conflicts, kernel upgrade and reboot requirements in Pacman's output."
arch_plan_install "$apply" "${packages[@]}"
