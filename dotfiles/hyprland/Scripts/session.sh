#!/usr/bin/env sh
# Portable uptime text for legacy Polybar module.
LC_ALL=C uptime -p | sed 's/^up //'
