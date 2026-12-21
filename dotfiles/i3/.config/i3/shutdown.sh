#!/usr/bin/env bash
# Keep the old launcher name, but require confirmation via the power menu.
exec "$(dirname -- "$0")/scripts/powermenu"
