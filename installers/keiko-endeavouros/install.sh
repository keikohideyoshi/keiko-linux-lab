#!/usr/bin/env bash
# Post-installation setup. Run as the normal desktop user.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
exec python3 -B "$here/installer.py" "$@"
