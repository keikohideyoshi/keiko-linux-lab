#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$here/../lib/arch-install.sh"
mode=scan; scan=0; apply=0; paths=()
while (( $# )); do
    case $1 in
        --install) mode=install; shift;;
        --apply) apply=1; shift;;
        --scan) scan=1; shift;;
        --path)
            (( $# >= 2 )) || arch_fail "Missing path."
            paths+=("$2"); shift 2;;
        -h|--help)
            echo "Usage: $0 [--path PATH]... [--scan]"
            echo "       $0 --install [--apply]  (Arch/EndeavourOS)"
            exit;;
        *) arch_fail "Unknown option: $1";;
    esac
done
if [[ $mode == install ]]; then
    (( ! scan && ! ${#paths[@]} )) || arch_fail "Do not combine installation and scanning."
    arch_plan_install "$apply" clamav
    exit
fi
(( ! apply )) || arch_fail "Use --scan to start a scan; --apply is for installation."
command -v clamscan >/dev/null || arch_fail "ClamAV not found. Install it and update its signature database first."
if (( ! ${#paths[@]} )); then
    (( EUID != 0 )) || arch_fail "Select explicit scan paths when running as root."
    paths=("$HOME")
fi
for i in "${!paths[@]}"; do
    paths[$i]=$(realpath -e -- "${paths[$i]}") || arch_fail "Selected path does not exist."
done
printf 'Read-only recursive scan targets:\n'; printf '  %s\n' "${paths[@]}"
(( scan )) || { echo "Preview only; no scan performed."; exit; }
status=0
clamscan --recursive=yes --follow-dir-symlinks=0 --follow-file-symlinks=0 -- "${paths[@]}" || status=$?
case $status in
    0) echo "ClamAV reported no detections in scanned files. This is not a guarantee of safety.";;
    1) echo "ClamAV reported detections. Review its output; nothing was removed." >&2;;
    2) echo "ClamAV reported a scan error. Do not treat this as a clean result." >&2;;
    *) printf 'ClamAV ended unexpectedly (exit %s).\n' "$status" >&2;;
esac
exit "$status"
