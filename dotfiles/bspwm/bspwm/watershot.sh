#!/usr/bin/env bash
# Legacy screenshot shortcut - let the user choose a capture and save location.
command -v flameshot >/dev/null 2>&1 || { echo "Flameshot missing." >&2; exit 1; }
exec flameshot gui
