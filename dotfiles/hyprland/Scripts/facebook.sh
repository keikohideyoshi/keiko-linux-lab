#!/usr/bin/env sh
# Optional web launcher. Use the user's default browser and profile.
command -v xdg-open >/dev/null 2>&1 || exit 1
exec xdg-open 'https://www.facebook.com/'
