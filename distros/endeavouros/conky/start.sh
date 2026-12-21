#!/usr/bin/env bash
# Launch the appropriate Conky config for the installed version.
# Does not terminate existing instances or change any other configuration.
set -euo pipefail
command -v conky >/dev/null || { echo "Conky is not installed." >&2; exit 1; }
dir="$(cd -- "$(dirname -- "$0")" && pwd)"
version=$(conky --version 2>&1) || exit 1
if [[ ! "$version" =~ [Cc]onky[[:space:]]+([0-9]+)\.([0-9]+) ]]; then
    echo "Could not determine Conky version." >&2
    exit 1
fi
major=$((10#${BASH_REMATCH[1]}))
minor=$((10#${BASH_REMATCH[2]}))
if ((major>1 || (major==1 && minor>=23))); then
    config="$dir/conky.conf"
    [[ -r "$config" ]] || config="$dir/.conkyrc"
else
    config="$dir/conky-legacy.conf"
fi
[[ -r "$config" ]] || { echo "Missing config: $config" >&2; exit 1; }
exec conky --config="$config"
