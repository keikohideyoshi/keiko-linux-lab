# Shared Arch package planner. Source from Bash; do not execute directly.
arch_fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
arch_name() { [[ $1 =~ ^[A-Za-z0-9_+@][A-Za-z0-9_+@.-]*$ ]]; }
arch_require_pacman() {
    command -v pacman >/dev/null || arch_fail "Pacman not found; this installer requires Arch Linux or a compatible derivative."
}
arch_plan_install() {
    local apply=$1 catalog pkg line
    shift
    local -a targets=() missing=()
    local -A available=() seen=()
    arch_require_pacman
    catalog=$(pacman -Slq) || arch_fail "Cannot read local sync databases. Check Pacman configuration."
    [[ -n $catalog ]] || arch_fail "Local sync databases are empty. Review your repositories first."
    while IFS= read -r line; do
        if arch_name "$line"; then available["$line"]=1; fi
    done <<< "$catalog"
    for pkg in "$@"; do
        arch_name "$pkg" || arch_fail "Invalid package name: $pkg"
        [[ ${seen[$pkg]:-} ]] && continue
        seen["$pkg"]=1
        targets+=("$pkg")
        [[ ${available[$pkg]:-} ]] || missing+=("$pkg")
    done
    (( ${#targets[@]} )) || arch_fail "No packages selected."
    printf 'Selected packages:\n'; printf '  %s\n' "${targets[@]}"
    if (( ${#missing[@]} )); then
        printf 'Unavailable in local sync databases:\n' >&2
        printf '  %s\n' "${missing[@]}" >&2
        arch_fail "Review repository availability, package names and multilib (if selected). No transaction started."
    fi
    printf 'Planned full upgrade + installation:'
    printf ' %q' pacman -Syu --needed -- "${targets[@]}"
    printf '\n'
    if (( ! apply )); then printf 'Preview only. No packages installed.\n'; return; fi
    (( EUID == 0 )) || arch_fail "Run as root only after reviewing the plan."
    pacman -Syu --needed -- "${targets[@]}"
}
arch_gpu_present() {
    local wanted=$1 device vendor class
    local sysfs=${2:-/sys/bus/pci/devices}
    for device in "$sysfs"/*; do
        [[ -r $device/vendor && -r $device/class ]] || continue
        read -r vendor < "$device/vendor"
        read -r class < "$device/class"
        [[ $vendor == "$wanted" && $class == 0x03* ]] && return 0
    done
    return 1
}
arch_show_gpu() {
    if command -v lspci >/dev/null; then
        lspci -nn | grep -Ei 'VGA|3D controller|Display controller' || :
    fi
}
arch_kernel_bases() {
    local modules=${1:-/usr/lib/modules} pkg file
    for file in "$modules"/*/pkgbase; do
        [[ -r $file ]] || continue
        read -r pkg < "$file" || continue
        arch_name "$pkg" || continue
        if pacman -Q "$pkg" >/dev/null 2>&1; then printf '%s\n' "$pkg"; fi
    done | sort -u
}
