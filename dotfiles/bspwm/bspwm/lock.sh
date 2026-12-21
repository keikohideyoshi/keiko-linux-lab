#!/usr/bin/env bash
# Solid background lock with the X11 locker.
command -v i3lock >/dev/null || { echo "i3lock is unavailable." >&2; exit 1; }
exec i3lock --nofork -c 1a1a1a
