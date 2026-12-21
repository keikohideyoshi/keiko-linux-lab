#!/usr/bin/env python3
"""Compact network rate text for a Polybar script module."""
import os
import sys
sys.dont_write_bytecode = True
from hardware_status import sample_network, speed

iface, rates = sample_network(os.environ.get("IFACE", ""), 1)
if not iface:
    print("Offline")
elif not rates:
    print("↓ —  ↑ —")
else:
    print(f"↓ {speed(rates[0])}  ↑ {speed(rates[1])}")
