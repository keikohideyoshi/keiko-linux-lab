#!/usr/bin/env bash
# Versioned, private package and service inventory; not a file backup.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
exec python3 -B "$here/inventory.py" "$@"
