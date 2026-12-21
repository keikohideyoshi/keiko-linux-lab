#!/usr/bin/env bash
# No fixed disks, no automatic sudo. Only explicitly named fstab mountpoints.
set -euo pipefail
if (( $# != 1 )) || [[ "$1" != /* ]]; then
    echo "Usage: mount.sh /absolute/fstab/mountpoint" >&2
    exit 2
fi
target=$1
findmnt --fstab --mountpoint "$target" --noheadings >/dev/null || {
    echo "Not an explicit fstab mountpoint: $target" >&2; exit 1;
}
if findmnt --mountpoint "$target" --noheadings >/dev/null; then
    echo "Already mounted: $target"
else
    mount -- "$target"
fi
