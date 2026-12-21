#!/usr/bin/env bash

# Keiko Linux Lab: shared Linux hardware probe.
exec python3 "$(dirname -- "$0")/scripts/hardware_status.py" frequency "$@"
