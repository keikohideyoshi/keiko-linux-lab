#!/usr/bin/env bash
# Keiko Linux Lab hardware probe.
exec python3 "$(dirname -- "$0")/hardware_status.py" frequency "$@"
