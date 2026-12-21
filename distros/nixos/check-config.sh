#!/usr/bin/env bash
# Parse only. No package install, channel change, rebuild, switch or sudo.
set -euo pipefail
dir="$(cd -- "$(dirname -- "$0")" && pwd)"
if ! command -v nix-instantiate >/dev/null 2>&1; then
    printf '%s\n' 'Nix is not installed; Nix syntax was NOT checked.' >&2
    exit 2
fi
for file in configuration.nix local.nix.example; do
    nix-instantiate --parse "$dir/$file" >/dev/null
    printf 'Syntax OK: %s\n' "$file"
done
for file in hardware-configuration.nix local.nix; do
    if [[ -f "$dir/$file" ]]; then
        nix-instantiate --parse "$dir/$file" >/dev/null
        printf 'Syntax OK: %s\n' "$file"
    else
        printf 'Local file not present (required to evaluate): %s\n' "$file"
    fi
done
printf '%s\n' 'Parse only; NixOS module evaluation, package build and activation have not been tested.'
