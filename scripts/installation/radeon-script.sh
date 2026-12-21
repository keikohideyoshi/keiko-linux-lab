#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$here/../lib/arch-install.sh"
apply=0; multilib=0; confirmed=0
while (( $# )); do
    case $1 in
        --32bit) multilib=1; shift;;
        --confirm-compatible) confirmed=1; shift;;
        --apply) apply=1; shift;;
        -h|--help)
            echo "Usage: $0 [--32bit] [--confirm-compatible] [--apply]"
            echo "Review GPU support for the amdgpu/RADV stack first."
            exit;;
        *) arch_fail "Unknown option: $1";;
    esac
done
arch_require_pacman
arch_show_gpu
arch_gpu_present 0x1002 || arch_fail "No AMD display-class PCI device detected."
packages=(mesa vulkan-radeon vulkan-icd-loader vulkan-tools linux-firmware-amdgpu)
(( ! multilib )) || packages+=(lib32-mesa lib32-vulkan-radeon lib32-vulkan-icd-loader)
if (( apply && ! confirmed )); then
    arch_fail "Verify exact GPU compatibility and add --confirm-compatible before applying."
fi
arch_plan_install "$apply" "${packages[@]}"
